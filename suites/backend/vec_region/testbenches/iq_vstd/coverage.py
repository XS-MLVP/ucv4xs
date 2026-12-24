"""Functional coverage model for the IssueQueueVstd native DUT.

Each formal group corresponds to one semantic target in the accepted design
spec (``COV-ENQ`` .. ``COV-CONFLICT``) and traces to exactly one behavior
requirement, one checkpoint and the scenarios that exercise it. Auxiliary
groups are isolated with ``capture=False`` so local self-checks never inflate
the formal DUT functional coverage.

The field names used below are the stable transaction-observation names that
the environment Monitor will produce from real DUT pins. They are not raw pin
aliases: the Monitor captures one coherent snapshot at the contract sampling
edge, an independent oracle computes the expected classification, and this
model records only the compared observation.
"""

from toffee import Bin, CoverGroupDef, CoverPointDef, Execution, Iff, RisingEdge


COV_ENQ = CoverGroupDef(
    "COV-ENQ",
    (
        CoverPointDef(
            "enq_accept",
            {
                "none": Bin.values(0),
                "port0": Bin.values(1),
                "port1": Bin.values(2),
                "dual": Bin.values(3),
            },
            description="COV-ENQ | R-ENQ | C-ENQ-ACCEPT | S-ENQ-SINGLE,S-ENQ-DUAL: sampled in_enq_0/1_valid and bits at the rising edge, occupying staging/fast entries",
        ),
        CoverPointDef(
            "allocation_slot",
            {
                "lowest": Bin.values(0),
                "next": Bin.values(1),
            },
            iff=Iff.not_equals("enq_accept", 0),
            description="COV-ENQ | R-ENQ | C-ENQ-ACCEPT | S-ENQ-DUAL: legal low-first target fast-entry classes versus the independent reference allocator, port0 before port1",
        ),
        CoverPointDef(
            "staging_state",
            {
                "idle": Bin.values(0),
                "occupied": Bin.values(1),
                "transferred": Bin.values(2),
            },
            description="COV-ENQ | R-ENQ | C-ENQ-ACCEPT | S-ENQ-STAGING-HOLD: staging occupancy and later transfer on an empty-fast-entry event",
        ),
        CoverPointDef(
            "payload_intact",
            {
                "intact": Bin.values(1),
            },
            iff=Iff.not_equals("enq_accept", 0),
            description="COV-ENQ | R-ENQ | C-ENQ-ACCEPT | S-ENQ-SINGLE,S-ENQ-STAGING-HOLD: accepted uop identity/payload compared bit-for-bit with input history at settlement",
        ),
    ),
)


COV_CAPACITY = CoverGroupDef(
    "COV-CAPACITY",
    (
        CoverPointDef(
            "can_accept",
            {"low": Bin.values(0), "high": Bin.values(1)},
            description="COV-CAPACITY | R-CAPACITY | C-CAPACITY | S-CAPACITY-BOUNDARY: out_canAccept sampled on a stable cycle after occupancy changes",
        ),
        CoverPointDef(
            "empty_fast_count",
            {
                "zero": Bin.values(0),
                "one": Bin.values(1),
                "two": Bin.values(2),
                "three": Bin.values(3),
                "thirteen": Bin.values(13),
                "fourteen": Bin.values(14),
            },
            description="COV-CAPACITY | R-CAPACITY | C-CAPACITY | S-CAPACITY-BOUNDARY: independent reference count of empty fast entries at the same stable cycle",
        ),
    ),
)


COV_FULL = CoverGroupDef(
    "COV-FULL",
    (
        CoverPointDef(
            "occupancy",
            {"full": Bin.values(0), "not_full": Bin.values(1)},
            description="COV-FULL | R-CAPACITY | C-CAPACITY | S-CAPACITY-BOUNDARY: zero empty fast entries (full) versus partially occupied",
        ),
        CoverPointDef(
            "staging_occupied",
            {"empty": Bin.values(0), "occupied": Bin.values(1)},
            description="COV-FULL | R-CAPACITY | C-CAPACITY | S-CAPACITY-BOUNDARY: staging slots still holding a uop while fast entries are exhausted",
        ),
        CoverPointDef(
            "can_accept_when_full",
            {"blocked": Bin.values(0)},
            iff=Iff.equals("below_two", 1),
            description="COV-FULL | R-CAPACITY | C-CAPACITY | S-CAPACITY-BOUNDARY: out_canAccept compared low when the empty fast count is below two",
        ),
    ),
)


COV_ISSUE = CoverGroupDef(
    "COV-ISSUE",
    (
        CoverPointDef(
            "issue_valid",
            {"low": Bin.values(0), "high": Bin.values(1)},
            description="COV-ISSUE | R-ISSUE | C-ISSUE-SELECT | S-ISSUE-OLDEST,S-ISSUE-EMPTY-NOREADY: out_deq_0_valid sampled before the active edge",
        ),
        CoverPointDef(
            "selected_group",
            {"none": Bin.values(0), "fast": Bin.values(1), "staging": Bin.values(2)},
            description="COV-ISSUE | R-ISSUE | C-ISSUE-SELECT | S-ISSUE-OLDEST: chosen entry family versus independent age model, fast group preferred",
        ),
        CoverPointDef(
            "select_kind",
            {
                "empty": Bin.values(0),
                "oldest_fast": Bin.values(1),
                "oldest_staging": Bin.values(2),
                "not_ready": Bin.values(3),
            },
            description="COV-ISSUE | R-ISSUE | C-ISSUE-SELECT | S-ISSUE-OLDEST,S-ISSUE-EMPTY-NOREADY: oldest-in-group selection versus no issue when nothing is ready",
        ),
        CoverPointDef(
            "empty_bits_zero",
            {"zero": Bin.values(0)},
            description="COV-ISSUE | R-ISSUE | C-ISSUE-SELECT | S-ISSUE-EMPTY-NOREADY: out_deq_0_bits compared as all zero whenever out_deq_0_valid is low",
        ),
        CoverPointDef(
            "dup_suppressed",
            {"not_selected": Bin.values(0)},
            description="COV-ISSUE | R-ISSUE | C-ISSUE-SELECT | S-ISSUE-DUP-SUPPRESS: already-issued entry compared as not selected before fail/flush/reset",
        ),
    ),
)


COV_WAKEUP = CoverGroupDef(
    "COV-WAKEUP",
    (
        CoverPointDef(
            "match_port",
            {
                "none": Bin.values(0),
                "gp": Bin.values(1),
                "fp": Bin.values(2),
                "vp": Bin.values(3),
            },
            description="COV-WAKEUP | R-WAKEUP | C-WAKEUP-BYPASS | S-WAKEUP-MATCH,S-WAKEUP-NO-MATCH: winning wakeup family versus independent pdest/psrc match record",
        ),
        CoverPointDef(
            "no_match_hold",
            {"not_ready": Bin.values(0)},
            iff=Iff.equals("no_match_hold_case", 1),
            description="COV-WAKEUP | R-WAKEUP | C-WAKEUP-BYPASS | S-WAKEUP-NO-MATCH: unmatched writeback compared as leaving a waiting srcState=0 entry not ready",
        ),
        CoverPointDef(
            "latch_source",
            {
                "src_state": Bin.values(0),
                "wakeup_match": Bin.values(1),
                "not_ready": Bin.values(2),
            },
            description="COV-WAKEUP | R-WAKEUP | C-WAKEUP-BYPASS | S-WAKEUP-LATCH: enqueue-time srcState/psrc/Ren latch versus input history",
        ),
        CoverPointDef(
            "vector_zero_extend",
            {"match": Bin.values(1), "mismatch": Bin.values(0)},
            iff=Iff.equals("is_vector", 1),
            description="COV-WAKEUP | R-WAKEUP | C-WAKEUP-BYPASS | S-WAKEUP-LATCH: 7-bit vector pdest zero-extended compared against 8-bit psrc",
        ),
        CoverPointDef(
            "bypass_visible",
            {"hidden": Bin.values(0), "visible": Bin.values(1)},
            description="COV-WAKEUP | R-WAKEUP | C-WAKEUP-BYPASS | S-WAKEUP-MATCH: bypassDelay_0/bypassSource_0_idx captured only while the woken entry is issued",
        ),
    ),
)


COV_RESP = CoverGroupDef(
    "COV-RESP",
    (
        CoverPointDef(
            "success_port",
            {
                "none": Bin.values(0),
                "is0": Bin.values(1),
                "is1": Bin.values(2),
                "both": Bin.values(3),
            },
            description="COV-RESP | R-RESP-SUCCESS | C-RESP-SUCCESS | S-RESP-SUCCESS,S-RESP-SUCCESS-MISMATCH: success response ports versus issued timing window",
        ),
        CoverPointDef(
            "release_count",
            {"zero": Bin.values(0), "one": Bin.values(1)},
            description="COV-RESP | R-RESP-SUCCESS | C-RESP-SUCCESS | S-RESP-SUCCESS: matched entry released exactly once; a double free remains an assertion failure, not a coverage target",
        ),
        CoverPointDef(
            "mismatch_ignored",
            {"ignored": Bin.values(1)},
            iff=Iff.equals("mismatch_case", 1),
            description="COV-RESP | R-RESP-SUCCESS | C-RESP-SUCCESS | S-RESP-SUCCESS-MISMATCH: unissued, wrong-window, or already-released success compared as having no occupancy effect",
        ),
    ),
)


COV_REPLAY = CoverGroupDef(
    "COV-REPLAY",
    (
        CoverPointDef(
            "fail_port",
            {
                "none": Bin.values(0),
                "is0": Bin.values(1),
                "is1": Bin.values(2),
                "both": Bin.values(3),
            },
            description="COV-REPLAY | R-RESP-FAIL | C-RESP-FAIL | S-RESP-FAIL: fail response ports versus issued timing window",
        ),
        CoverPointDef(
            "replay_observed",
            {"not_yet": Bin.values(0), "replayed": Bin.values(1)},
            description="COV-REPLAY | R-RESP-FAIL | C-RESP-FAIL | S-RESP-FAIL: failed entry remains occupied and is actually selected again after fail",
        ),
        CoverPointDef(
            "payload_preserved",
            {"preserved": Bin.values(1)},
            iff=Iff.equals("replay_observed", 1),
            description="COV-REPLAY | R-RESP-FAIL | C-RESP-FAIL | S-RESP-FAIL: failed entry payload compared with pre-fail input history at replay",
        ),
    ),
)


COV_FLUSH = CoverGroupDef(
    "COV-FLUSH",
    (
        CoverPointDef(
            "flush_match_count",
            {
                "zero": Bin.values(0),
                "one": Bin.values(1),
                "two": Bin.values(2),
                "three": Bin.values(3),
            },
            description="COV-FLUSH | R-FLUSH | C-FLUSH | S-FLUSH-MATCH: deleted set size versus independent ROB comparison model, level/isFormer included",
        ),
        CoverPointDef(
            "unrelated_kept",
            {"kept": Bin.values(1)},
            description="COV-FLUSH | R-FLUSH | C-FLUSH | S-FLUSH-MATCH: unrelated entries compared as keeping payload and relative age after flush",
        ),
        CoverPointDef(
            "inhibit_enq",
            {"not_same_cycle": Bin.values(0), "same_cycle": Bin.values(1)},
            description="COV-FLUSH | R-FLUSH | C-FLUSH | S-FLUSH-INHIBIT-ENQ: flush asserted while in_enq valid is high, new uop must not be accepted",
        ),
        CoverPointDef(
            "late_response",
            {
                "none": Bin.values(0),
                "late_success": Bin.values(1),
                "late_fail": Bin.values(2),
            },
            description="COV-FLUSH | R-FLUSH | C-FLUSH | S-FLUSH-LATE-RESP: late success/fail to a deleted entry is ignored and never revives it",
        ),
    ),
)


COV_RESET = CoverGroupDef(
    "COV-RESET",
    (
        CoverPointDef(
            "reset_active",
            {"released": Bin.values(0), "asserted": Bin.values(1)},
            description="COV-RESET | R-RESET | C-RESET | S-RESET-ASYNC: asynchronous reset phase versus released phase sampling",
        ),
        CoverPointDef(
            "issue_after_reset",
            {"low": Bin.values(0)},
            iff=Iff.equals("reset_active", 0),
            description="COV-RESET | R-RESET | C-RESET | S-RESET-ASYNC: out_deq_0_valid compared low after reset releases with prior in-flight entries",
        ),
        CoverPointDef(
            "can_accept_during_reset",
            {"high": Bin.values(1)},
            iff=Iff.equals("reset_active", 1),
            description="COV-RESET | R-RESET | C-RESET | S-RESET-CANACCEPT: out_canAccept compared from the empty-fast count rather than forced low by reset",
        ),
        CoverPointDef(
            "old_response_effect",
            {"none": Bin.values(0)},
            iff=Iff.equals("stale_response", 1),
            description="COV-RESET | R-RESET | C-RESET | S-RESET-ASYNC,S-RESET-CANACCEPT: stale success/fail after reset compared as reviving no entry",
        ),
    ),
)


COV_CONFLICT = CoverGroupDef(
    "COV-CONFLICT",
    (
        CoverPointDef(
            "competition",
            {
                "none": Bin.values(0),
                "success_flush": Bin.values(1),
                "fail_flush": Bin.values(2),
                "flush_enq": Bin.values(3),
            },
            description="COV-CONFLICT | R-RESP-SUCCESS,R-RESP-FAIL,R-FLUSH | C-RESP-SUCCESS,C-RESP-FAIL,C-FLUSH | S-RESP-SUCCESS-FLUSH,S-RESP-FAIL-FLUSH,S-FLUSH-INHIBIT-ENQ: same-cycle response/flush/entry competition",
        ),
        CoverPointDef(
            "delete_priority",
            {"deleted": Bin.values(1)},
            iff=Iff.not_equals("competition", 0),
            description="COV-CONFLICT | R-RESP-SUCCESS,R-RESP-FAIL,R-FLUSH | C-RESP-SUCCESS,C-RESP-FAIL,C-FLUSH | S-RESP-SUCCESS-FLUSH,S-RESP-FAIL-FLUSH: flush deletion compared as winning over success/fail retention",
        ),
        CoverPointDef(
            "single_live_copy",
            {"yes": Bin.values(1)},
            iff=Iff.not_equals("competition", 0),
            description="COV-CONFLICT | R-RESP-SUCCESS,R-RESP-FAIL,R-FLUSH | C-RESP-SUCCESS,C-RESP-FAIL,C-FLUSH | S-RESP-SUCCESS-FLUSH,S-RESP-FAIL-FLUSH: no surviving residue or double delete after a same-cycle delete",
        ),
    ),
)


COV_INGRESS_CONTRACT = CoverGroupDef(
    "COV-INGRESS-CONTRACT",
    (
        CoverPointDef(
            "staging_not_transferable",
            {"not_reached": Bin.values(0), "reached": Bin.values(1)},
            description="COV-INGRESS-CONTRACT | R-INGRESS-CONTRACT | C-INGRESS-CONTRACT | S-INGRESS-STAGING-PAYLOAD: staging held with no transferable fast entry; legal continuation is OPEN-ENV-INGRESS",
        ),
        CoverPointDef(
            "payload_merge",
            {"blocked": Bin.values(1), "merged": Bin.values(0)},
            description="COV-INGRESS-CONTRACT | R-INGRESS-CONTRACT | C-INGRESS-CONTRACT | S-INGRESS-STAGING-PAYLOAD: deferred pending upstream capacity/hold contract, not formal coverage credit",
        ),
    ),
)


COV_BYPASS_ENC = CoverGroupDef(
    "COV-BYPASS-ENC",
    (
        CoverPointDef(
            "multi_hit",
            {"none": Bin.values(0), "single": Bin.values(1), "multiple": Bin.values(2)},
            description="COV-BYPASS-ENC | R-BYPASS-ENC | C-BYPASS-ENC | S-BYPASS-MULTI-HIT: simultaneous wakeup hits; exact winning-priority encoding is OPEN-BYPASS-ENC",
        ),
        CoverPointDef(
            "source_port_consistent",
            {"consistent": Bin.values(1), "inconsistent": Bin.values(0)},
            description="COV-BYPASS-ENC | R-BYPASS-ENC | C-BYPASS-ENC | S-BYPASS-MULTI-HIT: only bypassSource_0_idx consistency with the winning port is checked, not the exact downstream code",
        ),
    ),
)


COV_MODEL_AUDIT = CoverGroupDef(
    "COV-MODEL-AUDIT",
    (
        CoverPointDef(
            "requirement_coverage",
            {"complete": Bin.values(1), "missing": Bin.values(0)},
            description="auxiliary self-check: every design requirement has a formal or explicitly deferred group",
        ),
        CoverPointDef(
            "checkpoint_link",
            {"linked": Bin.values(1), "missing": Bin.values(0)},
            description="auxiliary self-check: every formal group traces to a design checkpoint",
        ),
        CoverPointDef(
            "scenario_link",
            {"linked": Bin.values(1), "missing": Bin.values(0)},
            description="auxiliary self-check: every formal group traces to at least one verification scenario",
        ),
    ),
)


FORMAL_COVERAGE_TARGETS = (
    "COV-ENQ",
    "COV-CAPACITY",
    "COV-ISSUE",
    "COV-WAKEUP",
    "COV-RESP",
    "COV-REPLAY",
    "COV-FLUSH",
    "COV-RESET",
    "COV-FULL",
    "COV-CONFLICT",
)


COVERAGE_GROUPS = (
    COV_ENQ,
    COV_CAPACITY,
    COV_ISSUE,
    COV_WAKEUP,
    COV_RESP,
    COV_REPLAY,
    COV_FLUSH,
    COV_RESET,
    COV_FULL,
    COV_CONFLICT,
)


AUX_COVERAGE_GROUPS = (
    COV_INGRESS_CONTRACT,
    COV_BYPASS_ENC,
    COV_MODEL_AUDIT,
)


COVERAGE_TARGETS = {
    "COV-ENQ": {
        "group": COV_ENQ,
        "kind": "formal",
        "requirements": ("R-ENQ",),
        "checkpoints": ("C-ENQ-ACCEPT",),
        "scenarios": ("S-ENQ-SINGLE", "S-ENQ-DUAL", "S-ENQ-STAGING-HOLD"),
        "observes": ("in_enq_0/1_valid", "in_enq_0/1_bits", "staging/fast entry occupancy", "target fast-entry index"),
        "sampling": "monitor snapshot before rising edge, occupancy compared after the edge",
    },
    "COV-CAPACITY": {
        "group": COV_CAPACITY,
        "kind": "formal",
        "requirements": ("R-CAPACITY",),
        "checkpoints": ("C-CAPACITY",),
        "scenarios": ("S-CAPACITY-BOUNDARY",),
        "observes": ("out_canAccept", "reference empty-fast count"),
        "sampling": "stable cycle after occupancy changes",
    },
    "COV-ISSUE": {
        "group": COV_ISSUE,
        "kind": "formal",
        "requirements": ("R-ISSUE",),
        "checkpoints": ("C-ISSUE-SELECT",),
        "scenarios": ("S-ISSUE-OLDEST", "S-ISSUE-EMPTY-NOREADY", "S-ISSUE-DUP-SUPPRESS"),
        "observes": ("out_deq_0_valid", "out_deq_0_bits", "independent age model selection"),
        "sampling": "combinational selection before the rising edge, occupancy after",
    },
    "COV-WAKEUP": {
        "group": COV_WAKEUP,
        "kind": "formal",
        "requirements": ("R-WAKEUP",),
        "checkpoints": ("C-WAKEUP-BYPASS",),
        "scenarios": ("S-WAKEUP-MATCH", "S-WAKEUP-NO-MATCH", "S-WAKEUP-LATCH"),
        "observes": ("wakeup gp/fp/vp pdest", "issued psrc/gpRen/fpRen/vpRen", "bypassDelay_0", "bypassSource_0_idx"),
        "sampling": "same-cycle combinational match before the rising edge",
    },
    "COV-RESP": {
        "group": COV_RESP,
        "kind": "formal",
        "requirements": ("R-RESP-SUCCESS",),
        "checkpoints": ("C-RESP-SUCCESS",),
        "scenarios": ("S-RESP-SUCCESS", "S-RESP-SUCCESS-MISMATCH"),
        "observes": ("in_resps is0/is1 success", "issued timing window", "occupancy after edge"),
        "sampling": "response ports and issued timing before the consuming edge",
    },
    "COV-REPLAY": {
        "group": COV_REPLAY,
        "kind": "formal",
        "requirements": ("R-RESP-FAIL",),
        "checkpoints": ("C-RESP-FAIL",),
        "scenarios": ("S-RESP-FAIL",),
        "observes": ("in_resps is0/is1 fail", "issued flag clear", "replay selection"),
        "sampling": "fail ports before edge, replay selection in later cycles",
    },
    "COV-FLUSH": {
        "group": COV_FLUSH,
        "kind": "formal",
        "requirements": ("R-FLUSH",),
        "checkpoints": ("C-FLUSH",),
        "scenarios": ("S-FLUSH-MATCH", "S-FLUSH-INHIBIT-ENQ", "S-FLUSH-LATE-RESP"),
        "observes": ("in_flush bits", "live/deleted set", "same-cycle entry accept", "later issue set"),
        "sampling": "flush point before edge, deletion/live set and late response after",
    },
    "COV-RESET": {
        "group": COV_RESET,
        "kind": "formal",
        "requirements": ("R-RESET",),
        "checkpoints": ("C-RESET",),
        "scenarios": ("S-RESET-ASYNC", "S-RESET-CANACCEPT"),
        "observes": ("timing.reset", "occupancy", "out_deq_0_valid", "out_canAccept", "stale response effect"),
        "sampling": "asynchronous assertion and post-release stable cycles",
    },
    "COV-FULL": {
        "group": COV_FULL,
        "kind": "formal",
        "requirements": ("R-CAPACITY",),
        "checkpoints": ("C-CAPACITY",),
        "scenarios": ("S-CAPACITY-BOUNDARY",),
        "observes": ("empty-fast count zero", "staging occupancy", "out_canAccept"),
        "sampling": "stable cycle with all fast entries occupied",
    },
    "COV-CONFLICT": {
        "group": COV_CONFLICT,
        "kind": "formal",
        "requirements": ("R-RESP-SUCCESS", "R-RESP-FAIL", "R-FLUSH"),
        "checkpoints": ("C-RESP-SUCCESS", "C-RESP-FAIL", "C-FLUSH"),
        "scenarios": ("S-RESP-SUCCESS-FLUSH", "S-RESP-FAIL-FLUSH", "S-FLUSH-INHIBIT-ENQ"),
        "observes": ("same-cycle success/fail/flush/valid", "deleted set", "duplicate residue"),
        "sampling": "all competing channels captured in one snapshot before the edge",
    },
    "COV-INGRESS-CONTRACT": {
        "group": COV_INGRESS_CONTRACT,
        "kind": "auxiliary",
        "requirements": ("R-INGRESS-CONTRACT",),
        "checkpoints": ("C-INGRESS-CONTRACT",),
        "scenarios": ("S-INGRESS-STAGING-PAYLOAD",),
        "observes": ("staging payload", "occupancy", "out_canAccept"),
        "sampling": "deferred pending OPEN-ENV-INGRESS; capture=False local only",
    },
    "COV-BYPASS-ENC": {
        "group": COV_BYPASS_ENC,
        "kind": "auxiliary",
        "requirements": ("R-BYPASS-ENC",),
        "checkpoints": ("C-BYPASS-ENC",),
        "scenarios": ("S-BYPASS-MULTI-HIT",),
        "observes": ("bypassSource_0_idx", "winning wakeup port"),
        "sampling": "deferred pending OPEN-BYPASS-ENC; capture=False local only",
    },
    "COV-MODEL-AUDIT": {
        "group": COV_MODEL_AUDIT,
        "kind": "auxiliary",
        "requirements": (),
        "checkpoints": (),
        "scenarios": (),
        "observes": ("coverage model bookkeeping",),
        "sampling": "self-check only, capture=False",
    },
}


ALL_REQUIREMENTS = (
    "R-ENQ",
    "R-CAPACITY",
    "R-ISSUE",
    "R-WAKEUP",
    "R-RESP-SUCCESS",
    "R-RESP-FAIL",
    "R-FLUSH",
    "R-RESET",
    "R-INGRESS-CONTRACT",
    "R-BYPASS-ENC",
)


FORMAL_SCENARIOS = (
    "S-ENQ-SINGLE",
    "S-ENQ-DUAL",
    "S-ENQ-STAGING-HOLD",
    "S-CAPACITY-BOUNDARY",
    "S-ISSUE-OLDEST",
    "S-ISSUE-EMPTY-NOREADY",
    "S-ISSUE-DUP-SUPPRESS",
    "S-WAKEUP-MATCH",
    "S-WAKEUP-NO-MATCH",
    "S-WAKEUP-LATCH",
    "S-RESP-SUCCESS",
    "S-RESP-SUCCESS-MISMATCH",
    "S-RESP-SUCCESS-FLUSH",
    "S-RESP-FAIL",
    "S-RESP-FAIL-FLUSH",
    "S-FLUSH-MATCH",
    "S-FLUSH-INHIBIT-ENQ",
    "S-FLUSH-LATE-RESP",
    "S-RESET-ASYNC",
    "S-RESET-CANACCEPT",
)


GROUPS_BY_NAME = {name: target["group"] for name, target in COVERAGE_TARGETS.items()}


def assert_model_consistency():
    """Check the coverage bookkeeping against the accepted specification IDs.

    This audits only ID/ownership consistency. It does not sample a DUT, does
    not compare behavior and does not grant functional coverage credit.
    """
    missing_formal = [name for name in FORMAL_COVERAGE_TARGETS if name not in COVERAGE_TARGETS]
    assert not missing_formal, f"formal coverage target without definition: {missing_formal}"

    covered_requirements = set()
    known_scenarios = set(FORMAL_SCENARIOS)
    errors = []
    for name, target in COVERAGE_TARGETS.items():
        covered_requirements.update(target["requirements"])
        for checkpoint in target["checkpoints"]:
            if not checkpoint.startswith("C-"):
                errors.append(f"{name}: invalid checkpoint id {checkpoint!r}")
        for scenario in target["scenarios"]:
            if target["kind"] == "formal" and scenario not in known_scenarios:
                errors.append(f"{name}: unknown scenario {scenario!r}")
        if target["kind"] == "formal" and not target["checkpoints"]:
            errors.append(f"{name}: formal group without checkpoint")
        if target["kind"] == "formal" and not target["scenarios"]:
            errors.append(f"{name}: formal group without scenario")

    missing_requirements = [req for req in ALL_REQUIREMENTS if req not in covered_requirements]
    if missing_requirements:
        errors.append(f"requirements without coverage owner: {missing_requirements}")

    missing_checks = [cid for cid in DESIGN_CHECKPOINTS if cid not in COVERAGE_CHECKS]
    if missing_checks:
        errors.append(f"checkpoints without coverage check: {missing_checks}")

    for checkpoint, spec in COVERAGE_CHECKS.items():
        if not callable(spec.get("check")):
            errors.append(f"{checkpoint}: no sample callable")
        if spec.get("group_name") not in GROUPS_BY_NAME:
            errors.append(f"{checkpoint}: unknown group {spec.get('group_name')!r}")

    assert not errors, "; ".join(errors)
    return True


def instantiate_formal_coverage():
    """Instantiate the formal groups for a real Execution/Backend."""
    return [GROUPS_BY_NAME[name].instantiate(f"{name}.functional") for name in FORMAL_COVERAGE_TARGETS]


def instantiate_auxiliary_coverage():
    """Instantiate auxiliary groups with capture disabled."""
    names = (
        "COV-INGRESS-CONTRACT",
        "COV-BYPASS-ENC",
        "COV-MODEL-AUDIT",
    )
    return [GROUPS_BY_NAME[name].instantiate(f"{name}.audit", capture=False) for name in names]


DESIGN_CHECKPOINTS = (
    "C-ENQ-ACCEPT",
    "C-CAPACITY",
    "C-ISSUE-SELECT",
    "C-WAKEUP-BYPASS",
    "C-RESP-SUCCESS",
    "C-RESP-FAIL",
    "C-FLUSH",
    "C-RESET",
    "C-INGRESS-CONTRACT",
    "C-BYPASS-ENC",
)


def _sample_compared(group, observation):
    """Record one already-compared transaction snapshot on a formal group."""
    return group.sample(dict(observation))


def check_c_enq_accept(group, observation):
    """C-ENQ-ACCEPT: sample the monitor-compared enqueue classification."""
    return _sample_compared(group, observation)


def check_c_capacity(group, observation):
    """C-CAPACITY: sample out_canAccept against the reference empty-fast count."""
    return _sample_compared(group, observation)


def check_c_issue_select(group, observation):
    """C-ISSUE-SELECT: sample the age-model-compared issue selection."""
    return _sample_compared(group, observation)


def check_c_wakeup_bypass(group, observation):
    """C-WAKEUP-BYPASS: sample the compared wakeup match and bypass fields."""
    return _sample_compared(group, observation)


def check_c_resp_success(group, observation):
    """C-RESP-SUCCESS: sample success release and timing-window comparison."""
    return _sample_compared(group, observation)


def check_c_resp_fail(group, observation):
    """C-RESP-FAIL: sample fail clear/replay and payload preservation."""
    return _sample_compared(group, observation)


def check_c_flush(group, observation):
    """C-FLUSH: sample the compared flush deletion and live set."""
    return _sample_compared(group, observation)


def check_c_reset(group, observation):
    """C-RESET: sample asynchronous reset clearing and stale-response effect."""
    return _sample_compared(group, observation)


def check_c_ingress_contract(group, observation):
    """C-INGRESS-CONTRACT: sample the deferred staging-hold observation."""
    return _sample_compared(group, observation)


def check_c_bypass_enc(group, observation):
    """C-BYPASS-ENC: sample the deferred bypass source/port consistency."""
    return _sample_compared(group, observation)


def check_c_full(group, observation):
    """COV-FULL: sample the full-boundary snapshot after the capacity compare."""
    return _sample_compared(group, observation)


def check_c_conflict(group, observation):
    """COV-CONFLICT: sample a same-cycle competition after deletion is compared."""
    return _sample_compared(group, observation)


def bind_c_capacity_direct(group, clock, fields):
    """C-CAPACITY: optional direct-signal binding on the rising edge."""
    group.bind(trigger=RisingEdge(clock), fields=fields, strategy="auto")
    return group


def bind_c_full_direct(group, clock, fields):
    """C-FULL: optional direct-signal binding on the rising edge."""
    group.bind(trigger=RisingEdge(clock), fields=fields, strategy="auto")
    return group


COVERAGE_CHECKS = {
    "C-ENQ-ACCEPT": {
        "group": COV_ENQ,
        "group_name": "COV-ENQ",
        "requirement": "R-ENQ",
        "stimulus": "legal single/dual enqueue with distinct uop identities and staging hold",
        "sampling_mode": "monitor",
        "check": check_c_enq_accept,
        "fields": ("enq_accept", "allocation_slot", "staging_state", "payload_intact"),
        "trigger": "monitor snapshot on the enqueue rising edge, occupancy after",
        "comparison": "independent input uop history and low-first reference allocator",
    },
    "C-CAPACITY": {
        "group": COV_CAPACITY,
        "group_name": "COV-CAPACITY",
        "requirement": "R-CAPACITY",
        "stimulus": "legal occupancy sweep reaching empty-fast counts 0/1/2/14 and intermediate values",
        "sampling_mode": "monitor",
        "check": check_c_capacity,
        "fields": ("can_accept", "empty_fast_count"),
        "trigger": "monitor snapshot on a stable cycle after occupancy changes",
        "comparison": "out_canAccept versus independent empty-fast reference count",
    },
    "C-ISSUE-SELECT": {
        "group": COV_ISSUE,
        "group_name": "COV-ISSUE",
        "requirement": "R-ISSUE",
        "stimulus": "multiple ready fast entries, staging-only, single ready, empty, unready, and post-issue",
        "sampling_mode": "monitor",
        "check": check_c_issue_select,
        "fields": ("issue_valid", "selected_group", "select_kind", "empty_bits_zero", "dup_suppressed"),
        "trigger": "monitor snapshot of combinational selection before the rising edge",
        "comparison": "independent age model oldest-first selection and single-port comparison",
    },
    "C-WAKEUP-BYPASS": {
        "group": COV_WAKEUP,
        "group_name": "COV-WAKEUP",
        "requirement": "R-WAKEUP",
        "stimulus": "matching gp/fp/vp writeback, unmatched writeback, and enqueue latch with vector zero-extend",
        "sampling_mode": "monitor",
        "check": check_c_wakeup_bypass,
        "fields": ("match_port", "no_match_hold", "latch_source", "vector_zero_extend", "bypass_visible"),
        "trigger": "monitor snapshot of same-cycle match before the rising edge",
        "comparison": "winning wakeup port and delay versus independent writeback record",
    },
    "C-RESP-SUCCESS": {
        "group": COV_RESP,
        "group_name": "COV-RESP",
        "requirement": "R-RESP-SUCCESS",
        "stimulus": "issued entry receives matching and mismatching success in the timing window",
        "sampling_mode": "monitor",
        "check": check_c_resp_success,
        "fields": ("success_port", "release_count", "mismatch_ignored"),
        "trigger": "monitor snapshot of response ports before the consuming edge",
        "comparison": "release exactly once against independent issued/occupancy model",
    },
    "C-RESP-FAIL": {
        "group": COV_REPLAY,
        "group_name": "COV-REPLAY",
        "requirement": "R-RESP-FAIL",
        "stimulus": "issued entry receives matching fail and is replayed after becoming ready again",
        "sampling_mode": "monitor",
        "check": check_c_resp_fail,
        "fields": ("fail_port", "replay_observed", "payload_preserved"),
        "trigger": "monitor snapshot at fail and at the later replay selection",
        "comparison": "independent model confirms retained payload and one replay",
    },
    "C-FLUSH": {
        "group": COV_FLUSH,
        "group_name": "COV-FLUSH",
        "requirement": "R-FLUSH",
        "stimulus": "flush point over matched/younger/unrelated entries plus same-cycle enqueue and late response",
        "sampling_mode": "monitor",
        "check": check_c_flush,
        "fields": ("flush_match_count", "unrelated_kept", "inhibit_enq", "late_response"),
        "trigger": "monitor snapshot of flush point before edge, live set after",
        "comparison": "independent ROB comparison model for deletion and late-response ignore",
    },
    "C-RESET": {
        "group": COV_RESET,
        "group_name": "COV-RESET",
        "requirement": "R-RESET",
        "stimulus": "asynchronous reset with in-flight entries, then stale success/fail after release",
        "sampling_mode": "monitor",
        "check": check_c_reset,
        "fields": ("reset_active", "issue_after_reset", "can_accept_during_reset", "old_response_effect"),
        "trigger": "monitor snapshot at reset assertion and post-release stable cycles",
        "comparison": "independent occupancy reset and empty-count canAccept interpretation",
    },
    "C-INGRESS-CONTRACT": {
        "group": COV_INGRESS_CONTRACT,
        "group_name": "COV-INGRESS-CONTRACT",
        "requirement": "R-INGRESS-CONTRACT",
        "stimulus": "staging occupied and no transferable fast entry; contract pending OPEN-ENV-INGRESS",
        "sampling_mode": "monitor",
        "check": check_c_ingress_contract,
        "fields": ("staging_not_transferable", "payload_merge"),
        "trigger": "monitor snapshot while staging is held, capture=False auxiliary",
        "comparison": "deferred pending upstream capacity/hold contract, not formal credit",
    },
    "C-BYPASS-ENC": {
        "group": COV_BYPASS_ENC,
        "group_name": "COV-BYPASS-ENC",
        "requirement": "R-BYPASS-ENC",
        "stimulus": "multiple wakeup hits on one waiting entry, contract pending OPEN-BYPASS-ENC",
        "sampling_mode": "monitor",
        "check": check_c_bypass_enc,
        "fields": ("multi_hit", "source_port_consistent"),
        "trigger": "monitor snapshot of same-cycle bypass output, capture=False auxiliary",
        "comparison": "only winning-port consistency, exact encoding deferred pending downstream spec",
    },
    "C-FULL": {
        "group": COV_FULL,
        "group_name": "COV-FULL",
        "requirement": "R-CAPACITY",
        "stimulus": "legal occupancy sweep through the full fast array and a partially occupied stable state",
        "sampling_mode": "monitor",
        "check": check_c_full,
        "fields": ("occupancy", "staging_occupied", "can_accept_when_full"),
        "trigger": "monitor snapshot of a stable cycle after the capacity compare",
        "comparison": "full state versus independent empty-fast count and canAccept",
    },
    "C-CONFLICT": {
        "group": COV_CONFLICT,
        "group_name": "COV-CONFLICT",
        "requirement": "R-RESP-SUCCESS,R-RESP-FAIL,R-FLUSH",
        "stimulus": "success/fail plus flush and flush plus enqueue on one legal edge",
        "sampling_mode": "monitor",
        "check": check_c_conflict,
        "fields": ("competition", "delete_priority", "single_live_copy"),
        "trigger": "monitor snapshot of the competing channels before the edge and the deletion result after",
        "comparison": "independent model confirms one deletion outcome and no live residue",
    },
}


def build_coverage_execution(backend):
    """Instantiate formal groups and register them with one Execution."""
    groups = {name: target["group"].instantiate(f"{name}.functional") for name, target in COVERAGE_TARGETS.items() if target["kind"] == "formal"}
    execution = Execution(backend, coverage=list(groups.values()))
    return execution, groups


def build_auxiliary_execution(backend):
    """Instantiate capture=False auxiliary groups and register them."""
    names = ("COV-INGRESS-CONTRACT", "COV-BYPASS-ENC", "COV-MODEL-AUDIT")
    groups = {name: GROUPS_BY_NAME[name].instantiate(f"{name}.audit", capture=False) for name in names}
    execution = Execution(backend, coverage=list(groups.values()))
    return execution, groups


def register_checkpoint_samples(groups):
    """Bind each checkpoint to its real sample call and instantiated group."""
    registry = {}
    for checkpoint, spec in COVERAGE_CHECKS.items():
        group = groups[spec["group_name"]]
        registry[checkpoint] = {"spec": spec, "group": group, "sample": spec["check"]}
    return registry


def sample_checkpoint(registry, checkpoint, observation):
    """Sample one checkpoint after the shared monitor comparison path runs."""
    entry = registry[checkpoint]
    return entry["sample"](entry["group"], observation)


COVERAGE_POINT_GOALS = {
    "COV-ENQ": 100,
    "COV-CAPACITY": 100,
    "COV-ISSUE": 100,
    "COV-WAKEUP": 100,
    "COV-RESP": 100,
    "COV-REPLAY": 100,
    "COV-FLUSH": 100,
    "COV-RESET": 100,
    "COV-FULL": 100,
    "COV-CONFLICT": 100,
}


COVERAGE_POINT_WEIGHTS = {name: 1 for name in FORMAL_COVERAGE_TARGETS}
COVERAGE_POINT_IGNORED = {name: False for name in FORMAL_COVERAGE_TARGETS}


COVERAGE_CROSS_POLICY = {
    "COV-ENQ": {
        "mode": "dedicated_points",
        "points": ("enq_accept", "allocation_slot", "staging_state", "payload_intact"),
        "reason": "dual-port low-first allocation and staging hold are already distinct equivalence classes; dense cross adds no discriminating samples",
    },
    "COV-CAPACITY": {
        "mode": "dedicated_points",
        "points": ("can_accept", "empty_fast_count"),
        "reason": "canAccept is a pure function of empty-fast count, so the cross is the point pair itself",
    },
    "COV-ISSUE": {
        "mode": "dedicated_points",
        "points": ("selected_group", "select_kind", "empty_bits_zero", "dup_suppressed"),
        "reason": "high-risk crossings (fast-vs-staging and suppress-vs-empty) are encoded as explicit points instead of a full product",
    },
    "COV-WAKEUP": {
        "mode": "dedicated_points",
        "points": ("match_port", "no_match_hold", "latch_source", "vector_zero_extend", "bypass_visible"),
        "reason": "match family x latch x zero-extend are sampled as directional classes; multi-hit encoding stays deferred",
    },
    "COV-RESP": {
        "mode": "dedicated_points",
        "points": ("success_port", "release_count", "mismatch_ignored"),
        "reason": "success family x release-once x mismatch is a small contract domain; cross is the combined snapshot",
    },
    "COV-REPLAY": {
        "mode": "dedicated_points",
        "points": ("fail_port", "replay_observed", "payload_preserved"),
        "reason": "fail family and replay are a two-step history, not a per-cycle cross",
    },
    "COV-FLUSH": {
        "mode": "dedicated_points",
        "points": ("flush_match_count", "unrelated_kept", "inhibit_enq", "late_response"),
        "reason": "deletion set x level/isFormer x same-cycle enqueue are directional classes; late response is a history point",
    },
    "COV-RESET": {
        "mode": "dedicated_points",
        "points": ("reset_active", "issue_after_reset", "can_accept_during_reset", "old_response_effect"),
        "reason": "reset phase and stale response are separate history points; no dense cross required",
    },
    "COV-FULL": {
        "mode": "dedicated_points",
        "points": ("occupancy", "staging_occupied", "can_accept_when_full"),
        "reason": "full x staging x canAccept is a boundary triple sampled on the same stable snapshot",
    },
    "COV-CONFLICT": {
        "mode": "dedicated_points",
        "points": ("competition", "delete_priority", "single_live_copy"),
        "reason": "same-cycle success/fail/flush/enqueue competition is the highest-risk cross and is modeled as paired dedicated points",
    },
}


def assert_coverage_goals():
    """Verify goals, weights, ignore flags and cross decisions are not weakened."""
    errors = []
    for name in FORMAL_COVERAGE_TARGETS:
        if COVERAGE_POINT_GOALS.get(name) != 100:
            errors.append(f"{name}: goal must stay 100, got {COVERAGE_POINT_GOALS.get(name)!r}")
        if COVERAGE_POINT_WEIGHTS.get(name) != 1:
            errors.append(f"{name}: weight must stay 1, got {COVERAGE_POINT_WEIGHTS.get(name)!r}")
        if COVERAGE_POINT_IGNORED.get(name):
            errors.append(f"{name}: formal group must not be ignored")
        if name not in COVERAGE_CROSS_POLICY:
            errors.append(f"{name}: cross scope not declared")
        else:
            declared = set(COVERAGE_CROSS_POLICY[name]["points"])
            actual = {point for point in COVERAGE_TARGETS[name].get("cross_points", ())}
            if actual and not actual.issubset(declared):
                errors.append(f"{name}: cross point outside declared scope")
    assert not errors, "; ".join(errors)
    return True
