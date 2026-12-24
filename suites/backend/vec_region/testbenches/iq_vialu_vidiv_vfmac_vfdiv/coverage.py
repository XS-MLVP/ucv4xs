"""Functional coverage for IssueQueueVialuVidivVfmacVfdiv.

The formal groups model the active scenario classes in
``ut_project/docs/spec/verification/IssueQueueVialuVidivVfmacVfdiv.md`` and the
requirements/checkpoints in
``ut_project/docs/spec/design/IssueQueueVialuVidivVfmacVfdiv.md``.  Every
``CoverPointDef`` keeps the exact scenario, requirement, checkpoint and
``coverage_bin`` identity in ``description`` so this file can be audited
against the contracts without guessing.

Two sampling paths are declared here:

* direct signal groups are bound to the real clock and real output pins with
  ``bind(trigger=RisingEdge(clock), fields=..., strategy="auto")`` and are
  handed to ``Execution(backend, coverage=[...])``;
* transaction groups are sampled by the monitor on the same consumption path
  that performs the independent comparison (identity matching, cross-cycle
  results, response classification).  They are only *definitions* here; the
  environment stage wires the monitor calls.

A definition or a bin hit is not a hardware pass.  Actual counts are checked
from the same full ``RunToffee`` receipt after the tests execute.
"""

from toffee import Bin, CoverGroupDef, CoverPointDef, Execution, RisingEdge

__all__ = [
    "ACTIVE_SCENARIOS",
    "DEFERRED_SCENARIOS",
    "OUT_OF_DOMAIN_SCENARIOS",
    "COVERAGE_CONTRACT",
    "ENQ_COVERAGE",
    "XFER_COVERAGE",
    "ISSUE_COVERAGE",
    "COND_COVERAGE",
    "RESP_COVERAGE",
    "WAKEUP_COVERAGE",
    "FLUSH_COVERAGE",
    "CAP_COVERAGE",
    "BUSY_COVERAGE",
    "RESET_COVERAGE",
    "CAPACITY_SIGNALS",
    "BUSY_SIGNALS",
    "RESET_SIGNALS",
    "TRANSACTION_GROUP_DEFS",
    "TransactionCoverage",
    "build_signal_coverage",
    "build_signal_execution",
    "assert_traceability",
]


def _v(*values):
    """Small helper so multi-value bins stay readable."""
    return Bin.values(*values)


#: Value used for a group point that did not apply to one transaction sample.
#: It matches no declared bin, so it records an observation without a false hit.
NO_BIN = "__unobserved__"


# ---------------------------------------------------------------------------
# Enqueue / payload (R-ENQ, R-ENQ-PAYLOAD, C-ENQ, C-ENQ-PAYLOAD)
# ---------------------------------------------------------------------------

ENQ_COVERAGE = CoverGroupDef(
    "enq",
    (
        CoverPointDef(
            "S-ENQ-SINGLE",
            {"enq0": _v("enq0"), "enq1": _v("enq1")},
            description=(
                "R-ENQ C-ENQ S-ENQ-SINGLE COV-NORMAL/enq-single "
                "single-entry accept and identity"
            ),
        ),
        CoverPointDef(
            "S-ENQ-DUAL",
            {"dual": _v("dual")},
            description=(
                "R-ENQ C-ENQ S-ENQ-DUAL COV-NORMAL/enq-dual "
                "same-edge dual accept without identity swap"
            ),
        ),
        CoverPointDef(
            "S-ENQ-FLUSH-BLOCK",
            {"blocked": _v("blocked")},
            description=(
                "R-ENQ R-FLUSH C-ENQ C-FLUSH S-ENQ-FLUSH-BLOCK "
                "COV-RECOVERY/flush-enq-block flush blocks same-edge enqueue"
            ),
        ),
        CoverPointDef(
            "S-ENQ-OVERWRITE",
            {"overwrite": _v("overwrite")},
            description=(
                "R-ENQ C-ENQ S-ENQ-OVERWRITE COV-NORMAL/enq-overwrite "
                "legal transfer-style overwrite: old staging entry transfers to a "
                "free fast slot on the accept edge while the new payload cleanly "
                "occupies the staging slot"
            ),
        ),
        CoverPointDef(
            "S-ENQ-PAYLOAD-MAP",
            {
                "gp_ren": _v("gp_ren"),
                "fp_ren": _v("fp_ren"),
                "vp_ren": _v("vp_ren"),
                "imm_low5": _v("imm_low5"),
                "imm_type": _v("imm_type"),
            },
            description=(
                "R-ENQ-PAYLOAD C-ENQ-PAYLOAD S-ENQ-PAYLOAD-MAP "
                "COV-NORMAL/enq-payload-map inferred ren/imm/immType routing "
                "compared against the declared mapping"
            ),
        ),
    ),
)


# ---------------------------------------------------------------------------
# Stash to fast transfer (R-XFER, C-XFER)
# ---------------------------------------------------------------------------

XFER_COVERAGE = CoverGroupDef(
    "xfer",
    (
        CoverPointDef(
            "S-XFER-ONE-FREE",
            {"only_stash0": _v("only_stash0")},
            description=(
                "R-XFER C-XFER S-XFER-ONE-FREE COV-BOUNDARY/xfer-one-free "
                "one free fast slot transfers only stash 0"
            ),
        ),
        CoverPointDef(
            "S-XFER-TWO-FREE",
            {
                "stash0_lowest": _v("stash0_lowest"),
                "stash1_highest": _v("stash1_highest"),
            },
            description=(
                "R-XFER C-XFER S-XFER-TWO-FREE COV-NORMAL/xfer-two-free "
                "stash 0 to lowest and stash 1 to highest free slot"
            ),
        ),
        CoverPointDef(
            "S-XFER-NO-FREE",
            {"blocked": _v("blocked")},
            description=(
                "R-XFER C-XFER S-XFER-NO-FREE COV-BOUNDARY/xfer-no-free "
                "zero free fast slots keeps both stash entries"
            ),
        ),
        CoverPointDef(
            "S-XFER-REUSE",
            {
                "slot_reused": _v("slot_reused"),
                "can_accept_low": _v("can_accept_low"),
            },
            description=(
                "R-XFER C-XFER S-XFER-REUSE COV-RECOVERY/xfer-reuse "
                "released slot is reused independently of out_canAccept"
            ),
        ),
    ),
)


# ---------------------------------------------------------------------------
# Issue priority, age and payload identity (R-ISSUE-PRIORITY, C-ISSUE-*)
# ---------------------------------------------------------------------------

ISSUE_COVERAGE = CoverGroupDef(
    "issue",
    (
        CoverPointDef(
            "S-ISSUE-FAST-OVER-STASH",
            {"fast_over_stash": _v("fast_over_stash")},
            description=(
                "R-ISSUE-PRIORITY C-ISSUE-PRIORITY S-ISSUE-FAST-OVER-STASH "
                "COV-NORMAL/issue-fast-over-stash fast strictly beats stash"
            ),
        ),
        CoverPointDef(
            "S-ISSUE-AGE-FAST",
            {"oldest_fast": _v("oldest_fast")},
            description=(
                "R-ISSUE-PRIORITY C-ISSUE-PRIORITY S-ISSUE-AGE-FAST "
                "COV-NORMAL/issue-age-fast oldest fast entry wins"
            ),
        ),
        CoverPointDef(
            "S-ISSUE-AGE-STASH",
            {"oldest_stash": _v("oldest_stash")},
            description=(
                "R-ISSUE-PRIORITY C-ISSUE-PRIORITY S-ISSUE-AGE-STASH "
                "COV-NORMAL/issue-age-stash oldest stash entry wins"
            ),
        ),
        CoverPointDef(
            "S-ISSUE-IDENTITY",
            {"identity": _v("identity")},
            description=(
                "R-ISSUE-PRIORITY C-ISSUE-PRIORITY S-ISSUE-IDENTITY "
                "COV-NORMAL/issue-identity full out_deq_0 payload identity"
            ),
        ),
    ),
)


# ---------------------------------------------------------------------------
# Issue candidate conditions (R-ISSUE-COND, C-ISSUE-COND)
# ---------------------------------------------------------------------------

COND_COVERAGE = CoverGroupDef(
    "cond",
    (
        CoverPointDef(
            "S-COND-SRC-NOTREADY",
            {
                "gp_notready": _v("gp_notready"),
                "fp_notready": _v("fp_notready"),
                "vp_notready": _v("vp_notready"),
            },
            description=(
                "R-ISSUE-COND C-ISSUE-COND S-COND-SRC-NOTREADY "
                "COV-BOUNDARY/cond-src-notready gp/fp/vp source blocks issue"
            ),
        ),
        CoverPointDef(
            "S-COND-V0VL-NOTREADY",
            {
                "v0_notready": _v("v0_notready"),
                "vl_notready": _v("vl_notready"),
            },
            description=(
                "R-ISSUE-COND C-ISSUE-COND S-COND-V0VL-NOTREADY "
                "COV-BOUNDARY/cond-v0vl-notready V0/Vl source blocks issue"
            ),
        ),
        CoverPointDef(
            "S-COND-BUSY-BLOCK",
            {
                "normal_block": _v("normal_block"),
                "nonfixed_block": _v("nonfixed_block"),
            },
            description=(
                "R-ISSUE-COND C-ISSUE-COND S-COND-BUSY-BLOCK "
                "COV-BUSY/cond-busy-block busy table read blocks issue"
            ),
        ),
        CoverPointDef(
            "S-COND-RECOVER",
            {
                "src_recovered": _v("src_recovered"),
                "v0vl_recovered": _v("v0vl_recovered"),
                "busy_recovered": _v("busy_recovered"),
            },
            description=(
                "R-ISSUE-COND C-ISSUE-COND S-COND-RECOVER "
                "COV-RECOVERY/cond-recover blocking released without loss"
            ),
        ),
    ),
)


# ---------------------------------------------------------------------------
# Write-back response (R-RESP, C-RESP)
# ---------------------------------------------------------------------------

RESP_COVERAGE = CoverGroupDef(
    "resp",
    (
        CoverPointDef(
            "S-RESP-IS0-SUCCESS",
            {"is0_success": _v("is0_success")},
            description=(
                "R-RESP C-RESP S-RESP-IS0-SUCCESS "
                "COV-NORMAL/resp-is0-success is0 success removes entry"
            ),
        ),
        CoverPointDef(
            "S-RESP-IS0-FAIL",
            {"is0_fail": _v("is0_fail")},
            description=(
                "R-RESP C-RESP S-RESP-IS0-FAIL "
                "COV-RECOVERY/resp-is0-fail is0 fail clears issued and allows retry"
            ),
        ),
        CoverPointDef(
            "S-RESP-IS1-SUCCESS",
            {"is1_success": _v("is1_success")},
            description=(
                "R-RESP C-RESP S-RESP-IS1-SUCCESS "
                "COV-NORMAL/resp-is1-success is1 success removes entry"
            ),
        ),
        CoverPointDef(
            "S-RESP-IS1-FAIL",
            {"is1_fail": _v("is1_fail")},
            description=(
                "R-RESP C-RESP S-RESP-IS1-FAIL "
                "COV-RECOVERY/resp-is1-fail is1 fail clears issued and allows retry"
            ),
        ),
        CoverPointDef(
            "S-RESP-MISSING",
            {"missing": _v("missing")},
            description=(
                "R-RESP C-RESP S-RESP-MISSING COV-BOUNDARY/resp-missing "
                "missing response keeps the entry issued, no timeout"
            ),
        ),
        CoverPointDef(
            "S-RESP-CONFLICT",
            {"success_priority": _v("success_priority")},
            description=(
                "R-RESP C-RESP S-RESP-CONFLICT COV-RECOVERY/resp-conflict "
                "same-cycle success and fail removes exactly once"
            ),
        ),
    ),
)


# ---------------------------------------------------------------------------
# Source wakeup (R-WAKEUP, C-WAKEUP)
# ---------------------------------------------------------------------------

WAKEUP_COVERAGE = CoverGroupDef(
    "wakeup",
    (
        CoverPointDef(
            "S-WAKEUP-MATCH",
            {
                "gp": _v("gp"),
                "fp": _v("fp"),
                "v0": _v("v0"),
                "vl": _v("vl"),
                "vp": _v("vp"),
            },
            description=(
                "R-WAKEUP C-WAKEUP S-WAKEUP-MATCH COV-WAKEUP/wakeup-match "
                "five source types match and publish bypass delay/source"
            ),
        ),
        CoverPointDef(
            "S-WAKEUP-NEG",
            {
                "wen_low": _v("wen_low"),
                "pdest_mismatch": _v("pdest_mismatch"),
            },
            description=(
                "R-WAKEUP C-WAKEUP S-WAKEUP-NEG COV-WAKEUP/wakeup-negative "
                "wen=0 and pdest mismatch leave state unchanged"
            ),
        ),
        CoverPointDef(
            "S-WAKEUP-ENQ-SAME-CYCLE",
            {"same_cycle": _v("same_cycle")},
            description=(
                "R-WAKEUP C-WAKEUP S-WAKEUP-ENQ-SAME-CYCLE "
                "COV-WAKEUP/wakeup-enq-same-cycle enqueue and wakeup on one edge"
            ),
        ),
    ),
)


# ---------------------------------------------------------------------------
# Flush recovery (R-FLUSH, C-FLUSH)
# ---------------------------------------------------------------------------

FLUSH_COVERAGE = CoverGroupDef(
    "flush",
    (
        CoverPointDef(
            "S-FLUSH-YOUNGER",
            {"younger": _v("younger")},
            description=(
                "R-FLUSH C-FLUSH S-FLUSH-YOUNGER COV-RECOVERY/flush-younger "
                "strictly younger entries removed, older entries kept"
            ),
        ),
        CoverPointDef(
            "S-FLUSH-LEVEL1",
            {"level1": _v("level1"), "level0_cmp_kept": _v("level0_cmp_kept")},
            description=(
                "R-FLUSH C-FLUSH S-FLUSH-LEVEL1 COV-RECOVERY/flush-level1 "
                "level=1 exact match removed; level=0 exact match kept"
            ),
        ),
        CoverPointDef(
            "S-FLUSH-ISFORMER",
            {"isformer": _v("isformer")},
            description=(
                "R-FLUSH C-FLUSH S-FLUSH-ISFORMER COV-RECOVERY/flush-isformer "
                "entry isFormer=0 with flush isFormer=1 removed"
            ),
        ),
        CoverPointDef(
            "S-FLUSH-BLOCK-ENQ",
            {"blocked": _v("blocked")},
            description=(
                "R-FLUSH R-ENQ C-FLUSH C-ENQ S-FLUSH-BLOCK-ENQ "
                "COV-RECOVERY/flush-block-enq flush blocks same-edge enqueue"
            ),
        ),
        CoverPointDef(
            "S-FLUSH-NO-MATCH",
            {"no_match": _v("no_match"), "slot_reused": _v("slot_reused")},
            description=(
                "R-FLUSH C-FLUSH S-FLUSH-NO-MATCH COV-RECOVERY/flush-no-match "
                "no match keeps entries and free slots remain reusable"
            ),
        ),
    ),
)


# ---------------------------------------------------------------------------
# Capacity (R-CAP, C-CAP)
# ---------------------------------------------------------------------------

CAP_COVERAGE = CoverGroupDef(
    "capacity",
    (
        CoverPointDef(
            "S-CAP-12",
            {"fast12": _v("fast12")},
            description=(
                "R-CAP C-CAP S-CAP-12 COV-BOUNDARY/cap-12 "
                "12 valid fast entries still accept"
            ),
        ),
        CoverPointDef(
            "S-CAP-13",
            {"fast13": _v("fast13")},
            description=(
                "R-CAP C-CAP S-CAP-13 COV-BOUNDARY/cap-13 "
                "13 valid fast entries reject new enqueue"
            ),
        ),
        CoverPointDef(
            "S-CAP-14",
            {"fast14": _v("fast14")},
            description=(
                "R-CAP C-CAP S-CAP-14 COV-BOUNDARY/cap-14 "
                "14 valid fast entries reject new enqueue"
            ),
        ),
        CoverPointDef(
            "S-CAP-STASH-FULL",
            {"stash_full": _v("stash_full")},
            description=(
                "R-CAP C-CAP S-CAP-STASH-FULL COV-BOUNDARY/cap-stash-full "
                "full stash does not lower out_canAccept"
            ),
        ),
        CoverPointDef(
            "S-CAP-VALIDNUM",
            {
                "empty": _v("empty"),
                "stash_only": _v("stash_only"),
                "mixed": _v("mixed"),
                "fast_full": _v("fast_full"),
            },
            description=(
                "R-CAP C-CAP S-CAP-VALIDNUM COV-NORMAL/cap-validnum "
                "out_validNum equals stash + fast occupancy"
            ),
        ),
    ),
)


# ---------------------------------------------------------------------------
# Busy table output (R-BUSY, C-BUSY)
# ---------------------------------------------------------------------------

BUSY_COVERAGE = CoverGroupDef(
    "busy",
    (
        CoverPointDef(
            "S-BUSY-VP-FIXED",
            {"vp_fixed": _v("vp_fixed")},
            description=(
                "R-BUSY C-BUSY S-BUSY-VP-FIXED COV-BUSY/busy-vp-fixed "
                "vp fixed latency valid=1 bits=latency+3 nonFixed=0"
            ),
        ),
        CoverPointDef(
            "S-BUSY-V0-FIXED",
            {"v0_fixed": _v("v0_fixed")},
            description=(
                "R-BUSY C-BUSY S-BUSY-V0-FIXED COV-BUSY/busy-v0-fixed "
                "v0 fixed latency valid=1 bits=latency+3 nonFixed=0"
            ),
        ),
        CoverPointDef(
            "S-BUSY-BOTH-SAME",
            {"both_fixed": _v("both_fixed")},
            description=(
                "R-BUSY C-BUSY S-BUSY-BOTH-SAME COV-BUSY/busy-both-same "
                "vp and v0 groups valid on the same issue beat"
            ),
        ),
        CoverPointDef(
            "S-BUSY-NONFIXED",
            {
                "vp_nonfixed": _v("vp_nonfixed"),
                "v0_nonfixed": _v("v0_nonfixed"),
            },
            description=(
                "R-BUSY C-BUSY S-BUSY-NONFIXED COV-BUSY/busy-nonfixed "
                "fuType[23]/[25] set non-fixed-latency and clears valid"
            ),
        ),
        CoverPointDef(
            "S-BUSY-NONE",
            {"no_candidate": _v("no_candidate"), "no_write_enable": _v("no_write_enable")},
            description=(
                "R-BUSY C-BUSY S-BUSY-NONE COV-BUSY/busy-none "
                "no candidate or no write enable gives all-zero busy output"
            ),
        ),
    ),
)


# ---------------------------------------------------------------------------
# Reset (R-RESET, C-RESET)
# ---------------------------------------------------------------------------

RESET_COVERAGE = CoverGroupDef(
    "reset",
    (
        CoverPointDef(
            "S-RESET-INFLIGHT",
            {"inflight": _v("inflight")},
            description=(
                "R-RESET C-RESET S-RESET-INFLIGHT COV-RECOVERY/reset-inflight "
                "asynchronous reset empties outputs while entries are in flight"
            ),
        ),
        CoverPointDef(
            "S-RESET-RELEASE",
            {"released": _v("released")},
            description=(
                "R-RESET C-RESET S-RESET-RELEASE COV-RECOVERY/reset-release "
                "post-release accepts only new input, never old entries"
            ),
        ),
        CoverPointDef(
            "S-RESET-PRIORITY",
            {"priority": _v("priority")},
            description=(
                "R-RESET C-RESET S-RESET-PRIORITY COV-RECOVERY/reset-priority "
                "reset cancels overlapping enqueue/issue/response events"
            ),
        ),
    ),
)


# ---------------------------------------------------------------------------
# Deferred / open scope (defined for traceability, never sampled as a formal bin)
# ---------------------------------------------------------------------------
#
# These checkpoints are intentionally not bound to Execution and must not be
# counted as reached: the verification spec keeps them deferred until an
# independent contract exists.  They are declared here so the checkpoint ->
# coverage association is complete and auditable.

DEFERRED_COVERAGE = CoverGroupDef(
    "deferred_scope",
    (
        CoverPointDef(
            "S-ENQ-PAYLOAD-OP-DEFERRED",
            {"contract_pending": _v("contract_pending")},
            description=(
                "R-ENQ-PAYLOAD C-ENQ-PAYLOAD S-ENQ-PAYLOAD-OP-DEFERRED "
                "COV-BOUNDARY/enq-payload-deferred deferred: imm[31:5], "
                "srcType[3] and immType encoding need an independent consumer "
                "contract; never counted as a formal bin"
            ),
        ),
        CoverPointDef(
            "S-COND-OP03-DEFERRED",
            {"contract_pending": _v("contract_pending")},
            description=(
                "R-ISSUE-COND C-ISSUE-COND S-COND-OP03-DEFERRED "
                "COV-BOUNDARY/cond-op03-deferred deferred: internal "
                "status_deqPortIdx/status_blocked have no driveable pin; "
                "never counted as a formal bin"
            ),
        ),
        CoverPointDef(
            "S-RESET-RESIDUE-DEFERRED",
            {"contract_pending": _v("contract_pending")},
            description=(
                "R-RESET C-RESET S-RESET-RESIDUE-DEFERRED "
                "COV-RECOVERY/reset-residue-deferred deferred: internal "
                "payload/issued/timer/blocked residue is not observable; "
                "never counted as a formal bin"
            ),
        ),
        CoverPointDef(
            "S-PROTO-OPEN",
            {"contract_pending": _v("contract_pending")},
            description=(
                "R-PROTO C-PROTO S-PROTO-OPEN COV-NORMAL/proto-open deferred: "
                "OPEN-PROTO-01 issue/response phase contract is missing; "
                "never executed or counted as a formal bin"
            ),
        ),
        CoverPointDef(
            "C-PROTO",
            {"contract_pending": _v("contract_pending")},
            description=(
                "C-PROTO R-PROTO checkpoint placeholder for the open "
                "issue/response protocol contract; capture disabled"
            ),
        ),
        CoverPointDef(
            "S-FLUSH-ISSUE-OPEN",
            {"contract_pending": _v("contract_pending")},
            description=(
                "R-FLUSH-ISSUE C-FLUSH-ISSUE S-FLUSH-ISSUE-OPEN "
                "COV-RECOVERY/flush-issue-open deferred: OPEN-INTENT-01 "
                "consumer ignore duty is missing; never executed or counted "
                "as a formal bin"
            ),
        ),
        CoverPointDef(
            "C-FLUSH-ISSUE",
            {"contract_pending": _v("contract_pending")},
            description=(
                "C-FLUSH-ISSUE R-FLUSH-ISSUE checkpoint placeholder for the "
                "open flush/issue consumer contract; capture disabled"
            ),
        ),
    ),
)


# ---------------------------------------------------------------------------
# Direct-signal formal groups (real pins, rising-edge sampling)
# ---------------------------------------------------------------------------

CAPACITY_SIGNALS = CoverGroupDef(
    "capacity_signals",
    (
        CoverPointDef(
            "out_canAccept",
            {"low": _v(0), "high": _v(1)},
            description="R-CAP C-CAP direct observed out_canAccept",
        ),
        CoverPointDef(
            "out_validNum",
            {
                "empty": _v(0),
                "single": _v(1, 2),
                "near_full": _v(12, 13, 14),
                "full": _v(16),
            },
            description=(
                "R-CAP C-CAP direct observed out_validNum occupancy classes "
                "(stash + fast)"
            ),
        ),
    ),
)

BUSY_SIGNALS = CoverGroupDef(
    "busy_signals",
    (
        CoverPointDef(
            "vp_valid",
            {"low": _v(0), "high": _v(1)},
            description="R-BUSY C-BUSY direct observed vp busy valid",
        ),
        CoverPointDef(
            "vp_bits",
            {"zero": _v(0), "nonzero": _v(*range(1, 16))},
            description="R-BUSY C-BUSY direct observed vp busy bits",
        ),
        CoverPointDef(
            "vp_nonfixed",
            {"low": _v(0), "high": _v(1)},
            description="R-BUSY C-BUSY direct observed vp non-fixed flag",
        ),
        CoverPointDef(
            "v0_valid",
            {"low": _v(0), "high": _v(1)},
            description="R-BUSY C-BUSY direct observed v0 busy valid",
        ),
        CoverPointDef(
            "v0_bits",
            {"zero": _v(0), "nonzero": _v(*range(1, 16))},
            description="R-BUSY C-BUSY direct observed v0 busy bits",
        ),
        CoverPointDef(
            "v0_nonfixed",
            {"low": _v(0), "high": _v(1)},
            description="R-BUSY C-BUSY direct observed v0 non-fixed flag",
        ),
        CoverPointDef(
            "issue_valid",
            {"low": _v(0), "high": _v(1)},
            description=(
                "R-BUSY C-BUSY direct observed issue valid co-sampled with "
                "busy output"
            ),
        ),
    ),
)

RESET_SIGNALS = CoverGroupDef(
    "reset_signals",
    (
        CoverPointDef(
            "reset",
            {"low": _v(0), "high": _v(1)},
            description="R-RESET C-RESET direct observed reset level",
        ),
        CoverPointDef(
            "can_accept",
            {"low": _v(0), "high": _v(1)},
            description="R-RESET C-RESET direct observed canAccept during reset",
        ),
        CoverPointDef(
            "valid_num",
            {"empty": _v(0), "nonzero": _v(*range(1, 17))},
            description="R-RESET C-RESET direct observed validNum during reset",
        ),
        CoverPointDef(
            "issue_valid",
            {"low": _v(0), "high": _v(1)},
            description="R-RESET C-RESET direct observed issue valid during reset",
        ),
        CoverPointDef(
            "busy_valid",
            {"low": _v(0), "high": _v(1)},
            description="R-RESET C-RESET direct observed any busy valid during reset",
        ),
    ),
)


TRANSACTION_GROUP_DEFS = {
    "enq": ENQ_COVERAGE,
    "xfer": XFER_COVERAGE,
    "issue": ISSUE_COVERAGE,
    "cond": COND_COVERAGE,
    "resp": RESP_COVERAGE,
    "wakeup": WAKEUP_COVERAGE,
    "flush": FLUSH_COVERAGE,
    "capacity": CAP_COVERAGE,
    "busy": BUSY_COVERAGE,
    "reset": RESET_COVERAGE,
    "deferred": DEFERRED_COVERAGE,
}

# Groups that are counted as formal functional coverage.  The deferred scope
# group is registered for checkpoint traceability only and is never sampled.
FORMAL_GROUP_KEYS = (
    "enq",
    "xfer",
    "issue",
    "cond",
    "resp",
    "wakeup",
    "flush",
    "capacity",
    "busy",
    "reset",
)


# ---------------------------------------------------------------------------
# Contract index (requirement, checkpoint, coverage_bin per active scenario)
# ---------------------------------------------------------------------------

COVERAGE_CONTRACT = (
    ("S-ENQ-SINGLE", "R-ENQ", "C-ENQ", "enq", "COV-NORMAL/enq-single"),
    ("S-ENQ-DUAL", "R-ENQ", "C-ENQ", "enq", "COV-NORMAL/enq-dual"),
    ("S-ENQ-FLUSH-BLOCK", "R-ENQ", "C-ENQ", "enq", "COV-RECOVERY/flush-enq-block"),
    ("S-ENQ-OVERWRITE", "R-ENQ", "C-ENQ", "enq", "COV-NORMAL/enq-overwrite"),
    ("S-ENQ-PAYLOAD-MAP", "R-ENQ-PAYLOAD", "C-ENQ-PAYLOAD", "enq", "COV-NORMAL/enq-payload-map"),
    ("S-XFER-ONE-FREE", "R-XFER", "C-XFER", "xfer", "COV-BOUNDARY/xfer-one-free"),
    ("S-XFER-TWO-FREE", "R-XFER", "C-XFER", "xfer", "COV-NORMAL/xfer-two-free"),
    ("S-XFER-NO-FREE", "R-XFER", "C-XFER", "xfer", "COV-BOUNDARY/xfer-no-free"),
    ("S-XFER-REUSE", "R-XFER", "C-XFER", "xfer", "COV-RECOVERY/xfer-reuse"),
    ("S-ISSUE-FAST-OVER-STASH", "R-ISSUE-PRIORITY", "C-ISSUE-PRIORITY", "issue", "COV-NORMAL/issue-fast-over-stash"),
    ("S-ISSUE-AGE-FAST", "R-ISSUE-PRIORITY", "C-ISSUE-PRIORITY", "issue", "COV-NORMAL/issue-age-fast"),
    ("S-ISSUE-AGE-STASH", "R-ISSUE-PRIORITY", "C-ISSUE-PRIORITY", "issue", "COV-NORMAL/issue-age-stash"),
    ("S-ISSUE-IDENTITY", "R-ISSUE-PRIORITY", "C-ISSUE-PRIORITY", "issue", "COV-NORMAL/issue-identity"),
    ("S-COND-SRC-NOTREADY", "R-ISSUE-COND", "C-ISSUE-COND", "cond", "COV-BOUNDARY/cond-src-notready"),
    ("S-COND-V0VL-NOTREADY", "R-ISSUE-COND", "C-ISSUE-COND", "cond", "COV-BOUNDARY/cond-v0vl-notready"),
    ("S-COND-BUSY-BLOCK", "R-ISSUE-COND", "C-ISSUE-COND", "cond", "COV-BUSY/cond-busy-block"),
    ("S-COND-RECOVER", "R-ISSUE-COND", "C-ISSUE-COND", "cond", "COV-RECOVERY/cond-recover"),
    ("S-RESP-IS0-SUCCESS", "R-RESP", "C-RESP", "resp", "COV-NORMAL/resp-is0-success"),
    ("S-RESP-IS0-FAIL", "R-RESP", "C-RESP", "resp", "COV-RECOVERY/resp-is0-fail"),
    ("S-RESP-IS1-SUCCESS", "R-RESP", "C-RESP", "resp", "COV-NORMAL/resp-is1-success"),
    ("S-RESP-IS1-FAIL", "R-RESP", "C-RESP", "resp", "COV-RECOVERY/resp-is1-fail"),
    ("S-RESP-MISSING", "R-RESP", "C-RESP", "resp", "COV-BOUNDARY/resp-missing"),
    ("S-RESP-CONFLICT", "R-RESP", "C-RESP", "resp", "COV-RECOVERY/resp-conflict"),
    ("S-WAKEUP-MATCH", "R-WAKEUP", "C-WAKEUP", "wakeup", "COV-WAKEUP/wakeup-match"),
    ("S-WAKEUP-NEG", "R-WAKEUP", "C-WAKEUP", "wakeup", "COV-WAKEUP/wakeup-negative"),
    ("S-WAKEUP-ENQ-SAME-CYCLE", "R-WAKEUP", "C-WAKEUP", "wakeup", "COV-WAKEUP/wakeup-enq-same-cycle"),
    ("S-FLUSH-YOUNGER", "R-FLUSH", "C-FLUSH", "flush", "COV-RECOVERY/flush-younger"),
    ("S-FLUSH-LEVEL1", "R-FLUSH", "C-FLUSH", "flush", "COV-RECOVERY/flush-level1"),
    ("S-FLUSH-ISFORMER", "R-FLUSH", "C-FLUSH", "flush", "COV-RECOVERY/flush-isformer"),
    ("S-FLUSH-BLOCK-ENQ", "R-FLUSH", "C-FLUSH", "flush", "COV-RECOVERY/flush-block-enq"),
    ("S-FLUSH-NO-MATCH", "R-FLUSH", "C-FLUSH", "flush", "COV-RECOVERY/flush-no-match"),
    ("S-CAP-12", "R-CAP", "C-CAP", "capacity", "COV-BOUNDARY/cap-12"),
    ("S-CAP-13", "R-CAP", "C-CAP", "capacity", "COV-BOUNDARY/cap-13"),
    ("S-CAP-14", "R-CAP", "C-CAP", "capacity", "COV-BOUNDARY/cap-14"),
    ("S-CAP-STASH-FULL", "R-CAP", "C-CAP", "capacity", "COV-BOUNDARY/cap-stash-full"),
    ("S-CAP-VALIDNUM", "R-CAP", "C-CAP", "capacity", "COV-NORMAL/cap-validnum"),
    ("S-BUSY-VP-FIXED", "R-BUSY", "C-BUSY", "busy", "COV-BUSY/busy-vp-fixed"),
    ("S-BUSY-V0-FIXED", "R-BUSY", "C-BUSY", "busy", "COV-BUSY/busy-v0-fixed"),
    ("S-BUSY-BOTH-SAME", "R-BUSY", "C-BUSY", "busy", "COV-BUSY/busy-both-same"),
    ("S-BUSY-NONFIXED", "R-BUSY", "C-BUSY", "busy", "COV-BUSY/busy-nonfixed"),
    ("S-BUSY-NONE", "R-BUSY", "C-BUSY", "busy", "COV-BUSY/busy-none"),
    ("S-RESET-INFLIGHT", "R-RESET", "C-RESET", "reset", "COV-RECOVERY/reset-inflight"),
    ("S-RESET-RELEASE", "R-RESET", "C-RESET", "reset", "COV-RECOVERY/reset-release"),
    ("S-RESET-PRIORITY", "R-RESET", "C-RESET", "reset", "COV-RECOVERY/reset-priority"),
)

ACTIVE_SCENARIOS = tuple(item[0] for item in COVERAGE_CONTRACT)

DEFERRED_SCENARIOS = (
    "S-ENQ-PAYLOAD-OP-DEFERRED",
    "S-COND-OP03-DEFERRED",
    "S-RESET-RESIDUE-DEFERRED",
    "S-PROTO-OPEN",
    "S-FLUSH-ISSUE-OPEN",
)

OUT_OF_DOMAIN_SCENARIOS = (
    "S-ENQ-UPSTREAM-CAP-ILLEGAL",
    "S-ISSUE-CONSUMER-DUTY",
    "S-FLUSH-RANGE-DECISION",
    "S-WAKEUP-ENCODING-LEGALITY",
    "S-CAP-UPSTREAM-DISPATCH",
)


# ---------------------------------------------------------------------------
# Runtime sampling interfaces
# ---------------------------------------------------------------------------


class TransactionCoverage:
    """Own the transaction-sampled groups for one DUT instance.

    The monitor calls :meth:`sample` on the same snapshot it uses for the
    independent comparison.  Values are keyed by the formal point name
    (scenario ID) and must be one of the declared bin values.  No Python model
    of the DUT is created here.

    A single ``sample`` call describes one observed scenario execution.  The
    Toffee sampler requires a value for *every* point in the group, so points
    that did not apply to this observation are filled with
    :data:`NO_BIN` (a value that matches no declared bin).  This records the
    observation without granting coverage credit to an unexercised scenario:
    only the explicitly supplied bin counts as a hit.
    """

    def __init__(self):
        self._groups = {
            name: TRANSACTION_GROUP_DEFS[name].instantiate(f"{name}.transaction")
            for name in FORMAL_GROUP_KEYS
        }
        self._point_names = {
            name: tuple(
                point
                for point, _description in _definition_points(
                    TRANSACTION_GROUP_DEFS[name]
                )
            )
            for name in FORMAL_GROUP_KEYS
        }

    @property
    def groups(self):
        return tuple(self._groups.values())

    def group(self, name):
        return self._groups[name]

    def sample(self, group_name, point_values):
        """Sample the declared transaction points on the monitor path.

        ``point_values`` carries only the scenario(s) actually observed in this
        execution.  Every other point in the group is filled with
        :data:`NO_BIN`, which matches no bin and therefore adds no false hit.
        """
        values = {name: NO_BIN for name in self._point_names[group_name]}
        values.update(point_values)
        return self._groups[group_name].sample(values)


def _bind_direct(group, clock, fields, name):
    group.bind(trigger=RisingEdge(clock), fields=fields, strategy="auto")
    return group


def build_signal_coverage(clock, dut, transaction_coverage=None):
    """Bind the direct-signal groups and return the CoverageGroup instances.

    The caller owns the single ``Execution`` so drivers, monitors and coverage
    share one clock owner.  ``build_signal_execution`` remains a convenience for
    callers that only need coverage.
    """
    capacity = CAPACITY_SIGNALS.instantiate("capacity.signals")
    _bind_direct(
        capacity,
        clock,
        {
            "out_canAccept": dut.out_canAccept,
            "out_validNum": dut.out_validNum,
        },
        "capacity.signals",
    )

    busy = BUSY_SIGNALS.instantiate("busy.signals")
    _bind_direct(
        busy,
        clock,
        {
            "vp_valid": dut.out_toWbFuBusyTable_vpWbFuBusyTableIn_fromIssueQueue_0_valid,
            "vp_bits": dut.out_toWbFuBusyTable_vpWbFuBusyTableIn_fromIssueQueue_0_bits,
            "vp_nonfixed": dut.out_toWbFuBusyTable_vpWbFuBusyTableIn_fromIssueQueueNonFixedLatFu_0,
            "v0_valid": dut.out_toWbFuBusyTable_v0WbFuBusyTableIn_fromIssueQueue_0_valid,
            "v0_bits": dut.out_toWbFuBusyTable_v0WbFuBusyTableIn_fromIssueQueue_0_bits,
            "v0_nonfixed": dut.out_toWbFuBusyTable_v0WbFuBusyTableIn_fromIssueQueueNonFixedLatFu_0,
            "issue_valid": dut.out_deq_0_valid,
        },
        "busy.signals",
    )

    reset = RESET_SIGNALS.instantiate("reset.signals")
    _bind_direct(
        reset,
        clock,
        {
            "reset": dut.reset,
            "can_accept": dut.out_canAccept,
            "valid_num": dut.out_validNum,
            "issue_valid": dut.out_deq_0_valid,
            "busy_valid": dut.out_toWbFuBusyTable_vpWbFuBusyTableIn_fromIssueQueue_0_valid,
        },
        "reset.signals",
    )

    groups = [capacity, busy, reset]
    if transaction_coverage is not None:
        groups.extend(transaction_coverage.groups)
    return groups


def build_signal_execution(backend, clock, dut, transaction_coverage=None):
    """Bind the direct-signal groups and build one real Execution.

    Direct groups sample the real pins on the DUT clock.  When a
    ``TransactionCoverage`` instance is supplied its groups are registered in
    the same Execution so the monitor can sample them on its own consumption
    path; the monitor owns those calls.
    """
    groups = build_signal_coverage(clock, dut, transaction_coverage)
    return Execution(backend, coverage=groups)


def _definition_points(definition):
    """Return ``(name, description)`` pairs across supported Toffee layouts."""
    points = getattr(definition, "cover_points", None)
    if points is None:
        points = getattr(definition, "points", None)
    if points is None:
        points = getattr(definition, "coverpoint_defs", ())
    result = []
    for item in points:
        name = getattr(item, "name", None)
        description = getattr(item, "description", "") or ""
        if name is None and isinstance(item, (tuple, list)) and item:
            name = item[0]
            description = item[1] if len(item) > 1 and isinstance(item[1], str) else ""
        result.append((name, description))
    return result


def assert_traceability():
    """Local consistency check for scenario/checkpoint/bin identity.

    This is an artifact self-check only.  It proves that every active
    verification-spec scenario has exactly one formal point with the declared
    requirement/checkpoint/coverage_bin text; it does not execute the DUT and
    cannot create functional-coverage credit.
    """
    all_points = set()
    for scenario, requirement, checkpoint, group_name, coverage_bin in COVERAGE_CONTRACT:
        definition = TRANSACTION_GROUP_DEFS[group_name]
        matched = [
            description
            for name, description in _definition_points(definition)
            if name == scenario
        ]
        if not matched:
            raise AssertionError(f"missing coverage point {scenario}")
        description = matched[0]
        for token in (requirement, checkpoint, scenario, coverage_bin):
            if token not in description:
                raise AssertionError(
                    f"{scenario} description missing traceability token {token}"
                )
        all_points.add(scenario)
    missing = set(ACTIVE_SCENARIOS) - all_points
    if missing:
        raise AssertionError(f"active scenarios without formal points: {sorted(missing)}")
    return True
