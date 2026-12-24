"""Functional coverage model for the IssueQueueFaluFmul native DUT.

The declarations below follow the accepted design contract in
``docs/spec/design/IssueQueueFaluFmul.md`` (9 behavior groups / 15 requirements /
15 checkpoints) and the scenario contract in
``docs/spec/verification/IssueQueueFaluFmul.md`` (21 scenarios).

Every cover point carries the checkpoint id and the scenario ids it observes in
its ``description`` so the batch traceability checks can map declarations to the
accepted contract.  Sampling is intentionally split into two entry points:

* ``CoverageModel.bind_signal_groups`` binds the groups whose fields are direct
  DUT output pins to a rising clock edge (``out_validNum``, ``out_canAccept``,
  ``out_deq_0_*`` and the busy-table announcement).
* ``CoverageModel.sample_*`` accepts one immutable observation snapshot derived
  from the real DUT ports by the environment/monitor.  These functions are the
  declared observation path for events that need input/response history
  (enqueue accept, promotion, ready gating, response consume, flush, reset).

Cover bins only record observed values.  A hit is not a comparison and does not
prove the DUT behavior; the independent checker and completion obligations in
the verification spec remain responsible for that evidence.

Nothing in this module drives pins or changes the DUT clock.  The module is
import-safe (it only imports the Toffee coverage primitives) so later stages can
instantiate it from the environment fixture.
"""

from __future__ import annotations

from toffee import (
    Bin,
    CoverGroupDef,
    CoverPointDef,
    CrossDef,
    Execution,
    RisingEdge,
)

# ---------------------------------------------------------------------------
# Traceability: behavior group -> requirement -> checkpoint -> scenarios.
# ---------------------------------------------------------------------------

TRACE = {
    "enq": {
        "behavior_group": "G-ENQ",
        "requirements": ("R-ENQ-ACCEPT", "R-ENQ-OVERWRITE"),
        "checkpoints": ("C-ENQ-ACCEPT", "C-ENQ-OVERWRITE"),
        "scenarios": ("SC-ENQ-PAIR", "SC-ENQ-FLUSH-SUPPRESS", "SC-ENQ-OVERWRITE"),
        "observation": "in_enq_0/1_valid + in_flush_valid + out_validNum/post-deq identity",
    },
    "promote": {
        "behavior_group": "G-PROMOTE",
        "requirements": ("R-PROMOTE",),
        "checkpoints": ("C-PROMOTE",),
        "scenarios": ("SC-PROMOTE-TRANSFER", "SC-PROMOTE-NO-FREE"),
        "observation": "out_deq_0_bits_* identity after promotion + out_validNum occupancy",
    },
    "issue": {
        "behavior_group": "G-ISSUE",
        "requirements": ("R-ISSUE-PRIORITY",),
        "checkpoints": ("C-ISSUE-PRIORITY",),
        "scenarios": ("SC-ISSUE-FAST-FIRST", "SC-ISSUE-OLDEST", "SC-ISSUE-SINGLE"),
        "observation": "out_deq_0_valid and out_deq_0_bits_* identity fields",
    },
    "ready": {
        "behavior_group": "G-READY",
        "requirements": ("R-ISSUE-READY", "R-BUSYTABLE-SEMANTICS", "R-WAKEUP-PROTOCOL"),
        "checkpoints": ("C-ISSUE-READY", "C-BUSYTABLE", "C-WAKEUP"),
        "scenarios": (
            "SC-READY-ENQ",
            "SC-READY-BUSYTABLE-MASK",
            "SC-BUSYTABLE-SHIFT",
            "SC-WAKEUP-MATCH",
        ),
        "observation": "out_deq_0_valid composition vs srcState/wakeup/busyTable gating inputs",
    },
    "bypass": {
        "behavior_group": "G-BYPASS",
        "requirements": ("R-BYPASS",),
        "checkpoints": ("C-BYPASS",),
        "scenarios": ("SC-BYPASS",),
        "observation": "out_deq_0_bits_* source-ready/payload fields on a same-cycle bypass",
    },
    "resp": {
        "behavior_group": "G-RESP",
        "requirements": ("R-RESP-CONSUME", "R-CANCEL", "R-RESP-MATCH"),
        "checkpoints": ("C-RESP-CONSUME", "C-CANCEL", "C-RESP-MATCH"),
        "scenarios": ("SC-RESP-SUCCESS", "SC-CANCEL", "SC-RESP-MATCH-TIMING"),
        "observation": "out_validNum change after in_resps_* success/fail/cancel responses",
    },
    "flush": {
        "behavior_group": "G-FLUSH",
        "requirements": ("R-FLUSH", "R-FLUSH-RANGE"),
        "checkpoints": ("C-FLUSH", "C-FLUSH-RANGE"),
        "scenarios": ("SC-FLUSH-BRANCH", "SC-FLUSH-RANGE-BOUNDARY", "SC-ENQ-FLUSH-SUPPRESS"),
        "observation": "in_flush_* vs out_validNum and surviving deq identities",
    },
    "output": {
        "behavior_group": "G-OUTPUT",
        "requirements": ("R-STATUS",),
        "checkpoints": ("C-STATUS",),
        "scenarios": ("SC-STATUS",),
        "observation": "out_validNum/out_canAccept/out_toWbFuBusyTable_0_valid/bits",
    },
    "reset": {
        "behavior_group": "G-RESET",
        "requirements": ("R-RESET",),
        "checkpoints": ("C-RESET",),
        "scenarios": ("SC-RESET",),
        "observation": "out_validNum/out_canAccept/out_deq_0_valid/busyTable valid during and after reset",
    },
    "announce": {
        "behavior_group": "G-OUTPUT",
        "requirements": ("R-STATUS",),
        "checkpoints": ("C-STATUS",),
        "scenarios": ("SC-STATUS",),
        "observation": "out_deq_0_bits_fuType[14] versus busy-table announcement",
    },
}

# Scenario status copied from the accepted verification contract.  Deferred and
# out-of-domain entries stay visible here so a bin hit cannot silently promote
# them to passing evidence.
SCENARIO_STATUS = {
    "SC-ENQ-PAIR": "active",
    "SC-ENQ-FLUSH-SUPPRESS": "active",
    "SC-PROMOTE-TRANSFER": "active",
    "SC-PROMOTE-NO-FREE": "active",
    "SC-ISSUE-FAST-FIRST": "active",
    "SC-ISSUE-OLDEST": "active",
    "SC-ISSUE-SINGLE": "active",
    "SC-READY-ENQ": "active",
    "SC-READY-BUSYTABLE-MASK": "active",
    "SC-RESP-SUCCESS": "active",
    "SC-FLUSH-BRANCH": "active",
    "SC-STATUS": "active",
    "SC-RESET": "active",
    "SC-BYPASS": "deferred",
    "SC-CANCEL": "deferred",
    "SC-RESP-MATCH-TIMING": "deferred",
    "SC-FLUSH-RANGE-BOUNDARY": "deferred",
    "SC-ENQ-OVERWRITE": "deferred",
    "SC-BUSYTABLE-SHIFT": "deferred",
    "SC-WAKEUP-MATCH": "deferred",
    "SC-DEQ-BACKPRESSURE": "out-of-domain",
}

# ---------------------------------------------------------------------------
# Behavior-family cover groups.
# ---------------------------------------------------------------------------

ENQ_GROUP = CoverGroupDef(
    "enq",
    (
        CoverPointDef(
            "enq_req_count",
            {"none": Bin.values(0), "one": Bin.values(1), "two": Bin.values(2)},
            description="C-ENQ-ACCEPT SC-ENQ-PAIR: driving enq.req[i].valid lane count per cycle",
        ),
        CoverPointDef(
            "enq_accept_count",
            {"none": Bin.values(0), "one": Bin.values(1), "two": Bin.values(2)},
            description="C-ENQ-ACCEPT SC-ENQ-PAIR: accepted (registered) enqueue requests per edge",
        ),
        CoverPointDef(
            "enq_flush_suppress",
            {
                "no_request": Bin.values(0),
                "accepted": Bin.values(1),
                "suppressed_by_flush": Bin.values(2),
            },
            description="C-ENQ-ACCEPT SC-ENQ-FLUSH-SUPPRESS: same-cycle flush suppression of enqueue",
        ),
        CoverPointDef(
            "enq_overwrite_attempt",
            {"none": Bin.values(0), "repeat_unmoved": Bin.values(1)},
            description="C-ENQ-OVERWRITE SC-ENQ-OVERWRITE: repeated enqueue while staging entry unmoved (open contract)",
        ),
    ),
    crosses=(
        CrossDef(
            "enq_req_vs_accept",
            ("enq_req_count", "enq_accept_count"),
            include=(
                ("none", "none"),
                ("one", "none"),
                ("one", "one"),
                ("two", "none"),
                ("two", "one"),
                ("two", "two"),
            ),
            description="C-ENQ-ACCEPT SC-ENQ-PAIR: legal request/accept combinations",
        ),
    ),
    description="G-ENQ R-ENQ-ACCEPT R-ENQ-OVERWRITE C-ENQ-ACCEPT C-ENQ-OVERWRITE",
)

PROMOTE_GROUP = CoverGroupDef(
    "promote",
    (
        CoverPointDef(
            "promote_count",
            {"none": Bin.values(0), "one": Bin.values(1), "two": Bin.values(2)},
            description="C-PROMOTE SC-PROMOTE-TRANSFER: staging-to-fast transfers per edge (single/dual)",
        ),
        CoverPointDef(
            "free_fast_available",
            {"none": Bin.values(0), "available": Bin.values(1)},
            description="C-PROMOTE SC-PROMOTE-TRANSFER: idle fast entry available for promotion",
        ),
        CoverPointDef(
            "promote_blocked_no_free",
            {"not_blocked": Bin.values(0), "blocked_no_free": Bin.values(1)},
            description="C-PROMOTE SC-PROMOTE-NO-FREE: staging entry retained when no idle fast entry exists",
        ),
    ),
    description="G-PROMOTE R-PROMOTE C-PROMOTE",
)

ISSUE_GROUP = CoverGroupDef(
    "issue",
    (
        CoverPointDef(
            "deq_valid",
            {"idle": Bin.values(0), "valid": Bin.values(1)},
            description="C-ISSUE-PRIORITY SC-ISSUE-SINGLE: single deq port valid per cycle",
        ),
        CoverPointDef(
            "issue_source",
            {"none": Bin.values(0), "fast": Bin.values(1), "staging": Bin.values(2)},
            description="C-ISSUE-PRIORITY SC-ISSUE-FAST-FIRST: fast entries preferred over staging entries",
        ),
        CoverPointDef(
            "issue_identity_agrees",
            {"no_issue": Bin.values(0), "agrees": Bin.values(1)},
            description="C-ISSUE-PRIORITY SC-ISSUE-OLDEST: selected identity versus independent oldest model",
        ),
    ),
    crosses=(
        CrossDef(
            "deq_vs_source",
            ("deq_valid", "issue_source"),
            include=(("idle", "none"), ("valid", "fast"), ("valid", "staging")),
            description="C-ISSUE-PRIORITY SC-ISSUE-FAST-FIRST: legal valid/source combinations",
        ),
    ),
    description="G-ISSUE R-ISSUE-PRIORITY C-ISSUE-PRIORITY",
)

READY_GROUP = CoverGroupDef(
    "ready",
    (
        CoverPointDef(
            "ready_gate",
            {
                "not_applicable": Bin.values(0),
                "ready_issued": Bin.values(1),
                "blocked_src": Bin.values(2),
                "blocked_issued": Bin.values(3),
                "blocked_deq_port": Bin.values(4),
                "blocked_busytable": Bin.values(5),
            },
            description="C-ISSUE-READY SC-READY-ENQ: source/issued/port/busy-table gating of a candidate",
        ),
        CoverPointDef(
            "busytable_conflict",
            {"clear": Bin.values(0), "conflict": Bin.values(1)},
            description="C-ISSUE-READY C-BUSYTABLE SC-READY-BUSYTABLE-MASK: latency+4 shifted busy-table low bit",
        ),
        CoverPointDef(
            "busytable_gate",
            {
                "not_gated": Bin.values(0),
                "gated_fpwen_no_futype23": Bin.values(1),
                "ignored_not_fpwen": Bin.values(2),
                "ignored_futype23": Bin.values(3),
            },
            description="C-ISSUE-READY SC-READY-BUSYTABLE-MASK: gate only when fpWen=1 and fuType[23]=0",
        ),
        CoverPointDef(
            "wakeup_match",
            {"none": Bin.values(0), "matched": Bin.values(1), "unmatched": Bin.values(2)},
            description="C-WAKEUP SC-WAKEUP-MATCH: M4/M2/M2+1 wakeup match outcome (open protocol)",
        ),
    ),
    crosses=(
        CrossDef(
            "busytable_gate_vs_conflict",
            ("busytable_conflict", "busytable_gate"),
            include=(
                ("clear", "not_gated"),
                ("conflict", "gated_fpwen_no_futype23"),
                ("conflict", "ignored_not_fpwen"),
                ("conflict", "ignored_futype23"),
            ),
            description="C-ISSUE-READY SC-READY-BUSYTABLE-MASK: legal busy-table mask combinations",
        ),
    ),
    description="G-READY R-ISSUE-READY R-BUSYTABLE-SEMANTICS R-WAKEUP-PROTOCOL C-ISSUE-READY",
)

BYPASS_GROUP = CoverGroupDef(
    "bypass",
    (
        CoverPointDef(
            "bypass_condition",
            {"none": Bin.values(0), "present": Bin.values(1)},
            description="C-BYPASS SC-BYPASS: same-cycle enqueue/promotion/wakeup bypass condition (inferred)",
        ),
        CoverPointDef(
            "bypass_matches_direct",
            {"not_applicable": Bin.values(0), "matches": Bin.values(1)},
            description="C-BYPASS SC-BYPASS: bypass result versus direct path (protocol pending)",
        ),
    ),
    description="G-BYPASS R-BYPASS C-BYPASS",
)

RESP_GROUP = CoverGroupDef(
    "resp",
    (
        CoverPointDef(
            "response_kind",
            {
                "none": Bin.values(0),
                "success": Bin.values(1),
                "fail": Bin.values(2),
                "cancel": Bin.values(3),
                "unmatched": Bin.values(4),
            },
            description="C-RESP-CONSUME SC-RESP-SUCCESS: success/fail/cancel/unmatched response observed",
        ),
        CoverPointDef(
            "response_match",
            {"no_response": Bin.values(0), "matched": Bin.values(1), "not_matched": Bin.values(2)},
            description="C-RESP-MATCH SC-RESP-MATCH-TIMING: response matched an in-flight issued entry",
        ),
        CoverPointDef(
            "response_effect",
            {
                "no_change": Bin.values(0),
                "consumed_one": Bin.values(1),
                "cancel_updated": Bin.values(2),
            },
            description="C-RESP-CONSUME C-CANCEL SC-CANCEL: occupancy/ready effect of a response event",
        ),
    ),
    description="G-RESP R-RESP-CONSUME R-CANCEL R-RESP-MATCH C-RESP-CONSUME",
)

FLUSH_GROUP = CoverGroupDef(
    "flush",
    (
        CoverPointDef(
            "flush_valid",
            {"inactive": Bin.values(0), "active": Bin.values(1)},
            description="C-FLUSH SC-FLUSH-BRANCH: flush request present",
        ),
        CoverPointDef(
            "flush_level",
            {"not_applicable": Bin.values(0), "level_0": Bin.values(1), "level_1": Bin.values(2)},
            description="C-FLUSH SC-FLUSH-BRANCH: flush level encoding",
        ),
        CoverPointDef(
            "flush_branch",
            {
                "no_hit": Bin.values(0),
                "level_exact": Bin.values(1),
                "newer_robidx": Bin.values(2),
                "isformer_rule": Bin.values(3),
            },
            description="C-FLUSH C-FLUSH-RANGE SC-FLUSH-BRANCH: three-branch hit or out-of-range retain",
        ),
        CoverPointDef(
            "flush_enq_suppressed",
            {"not_applicable": Bin.values(0), "suppressed": Bin.values(1)},
            description="C-ENQ-ACCEPT SC-ENQ-FLUSH-SUPPRESS: same-cycle flush suppresses enqueue",
        ),
    ),
    description="G-FLUSH R-FLUSH R-FLUSH-RANGE C-FLUSH C-FLUSH-RANGE",
)

OUTPUT_GROUP = CoverGroupDef(
    "output",
    (
        CoverPointDef(
            "valid_num_bucket",
            {
                "empty": Bin.values(0),
                "staging": Bin.ranges((1, 2)),
                "partial": Bin.ranges((3, 17)),
                "near_full": Bin.ranges((18, 19)),
                "full": Bin.values(20),
            },
            description="C-STATUS SC-STATUS: out_validNum (2 staging + 18 fast) occupancy bucket",
        ),
        CoverPointDef(
            "can_accept",
            {"low": Bin.values(0), "high": Bin.values(1)},
            description="C-STATUS SC-STATUS: out_canAccept fast-entry free-slot >= 2 indicator",
        ),
        CoverPointDef(
            "busytable_valid",
            {"low": Bin.values(0), "high": Bin.values(1)},
            description="C-STATUS SC-STATUS: busy-table announcement valid on the sampled cycle",
        ),
        CoverPointDef(
            "busytable_bits",
            {
                "zero": Bin.values(0),
                "small": Bin.ranges((1, 4)),
                "large": Bin.ranges((5, 15)),
            },
            description="C-STATUS SC-STATUS: announced latency+3 value (4 bits)",
        ),
    ),
    crosses=(
        CrossDef(
            "valid_num_vs_can_accept",
            ("valid_num_bucket", "can_accept"),
            include=(
                ("empty", "high"),
                ("staging", "high"),
                ("partial", "high"),
                ("partial", "low"),
                ("near_full", "high"),
                ("near_full", "low"),
                ("full", "low"),
            ),
            description="C-STATUS SC-STATUS: occupancy versus canAccept boundary",
        ),
    ),
    description="G-OUTPUT R-STATUS C-STATUS",
)

RESET_GROUP = CoverGroupDef(
    "reset",
    (
        CoverPointDef(
            "reset_active",
            {"inactive": Bin.values(0), "active": Bin.values(1)},
            description="C-RESET SC-RESET: asynchronous active-high reset level",
        ),
        CoverPointDef(
            "post_reset_empty",
            {"not_applicable": Bin.values(0), "empty": Bin.values(1)},
            description="C-RESET SC-RESET: validNum=0/canAccept=1 after reset release",
        ),
    ),
    description="G-RESET R-RESET C-RESET",
)

ANNOUNCE_GROUP = CoverGroupDef(
    "announce",
    (
        CoverPointDef(
            "announce_futype14",
            {"clear": Bin.values(0), "fu_type_14_set": Bin.values(1)},
            description="C-STATUS SC-STATUS: issued fuType[14]=1 must not announce busy-table",
        ),
    ),
    description="G-OUTPUT R-STATUS C-STATUS (derived from out_deq_0_bits_fuType[14])",
)

SELFCHECK_GROUP = CoverGroupDef(
    "selfcheck",
    (
        CoverPointDef(
            "trace_complete",
            {"incomplete": Bin.values(0), "complete": Bin.values(1)},
            description="selfcheck: every checkpoint has a declared functional cover group",
        ),
        CoverPointDef(
            "bins_nonempty",
            {"incomplete": Bin.values(0), "complete": Bin.values(1)},
            description="selfcheck: every declared cover point has at least one bin",
        ),
    ),
    description="local auxiliary self-check group (capture=False)",
)

FUNCTIONAL_GROUPS = (
    ENQ_GROUP,
    PROMOTE_GROUP,
    ISSUE_GROUP,
    READY_GROUP,
    BYPASS_GROUP,
    RESP_GROUP,
    FLUSH_GROUP,
    OUTPUT_GROUP,
    RESET_GROUP,
    ANNOUNCE_GROUP,
)

GROUP_BY_NAME = {group.name: group for group in FUNCTIONAL_GROUPS}


def checkpoint_ids() -> set:
    """Return every checkpoint id referenced by the functional declarations."""

    ids = set()
    for group in FUNCTIONAL_GROUPS:
        for point in group.points:
            for token in point.description.split():
                if token.startswith("C-"):
                    ids.add(token)
    return ids


def declared_checkpoints() -> set:
    """Return checkpoint ids from the accepted design trace."""

    ids = set()
    for entry in TRACE.values():
        ids.update(entry["checkpoints"])
    return ids


def traceability_gaps() -> dict:
    """Return declared checkpoints without a group and referenced ones unknown."""

    referenced = checkpoint_ids()
    declared = declared_checkpoints()
    return {
        "checkpoints_without_group": sorted(declared - referenced),
        "unknown_checkpoint_references": sorted(referenced - declared),
    }


def definition_summary() -> dict:
    """Return the declared functional coverage size for review records."""

    points = [point for group in FUNCTIONAL_GROUPS for point in group.points]
    crosses = [cross for group in FUNCTIONAL_GROUPS for cross in group.crosses]
    return {
        "functional_groups": len(FUNCTIONAL_GROUPS),
        "cover_points": len(points),
        "bins": sum(len(point.bins) for point in points),
        "crosses": len(crosses),
        "cross_bins": sum(len(cross.include or ()) for cross in crosses),
        "auxiliary_selfcheck_groups": 1,
    }


class CoverageModel:
    """Instantiate and sample the functional coverage groups for this DUT.

    ``capture=False`` is used for the auxiliary self-check group so that local
    sampling during fixture selftests does not leak into the formal functional
    coverage report.
    """

    def __init__(self) -> None:
        self.instances = {
            group.name: group.instantiate(f"IssueQueueFaluFmul.{group.name}")
            for group in FUNCTIONAL_GROUPS
        }
        self.selfcheck = SELFCHECK_GROUP.instantiate(
            "IssueQueueFaluFmul.selfcheck", capture=False
        )
        self.bound = False

    # -- direct signal bindings ------------------------------------------------

    def bind_signal_groups(self, clock, pins) -> "CoverageModel":
        """Bind the only group whose fields map one-to-one to real output pins.

        ``pins`` is the native DUT object; the named attributes are the actual
        exported ports of ``DUTIssueQueueFaluFmul``.  All other groups carry
        derived event classifications (accept count, oldest identity, response
        match, flush branch, futype14 bit) and are sampled through
        ``sample_*`` from the monitor snapshot instead of being bound to a raw
        pin, so a pin value is never mistaken for an event classification.
        """

        self.instances["output"].bind(
            trigger=RisingEdge(clock),
            fields={
                "valid_num_bucket": pins.out_validNum,
                "can_accept": pins.out_canAccept,
                "busytable_valid": pins.out_toWbFuBusyTable_fpWbFuBusyTableIn_fromIssueQueue_0_valid,
                "busytable_bits": pins.out_toWbFuBusyTable_fpWbFuBusyTableIn_fromIssueQueue_0_bits,
            },
            strategy="auto",
        )
        self.bound = True
        return self

    def coverage(self):
        """Return instantiated groups to hand to ``Execution(coverage=...)``."""

        return [self.instances[name] for name in (g.name for g in FUNCTIONAL_GROUPS)]

    # -- derived-event sampling ------------------------------------------------
    # Each sampler takes one immutable snapshot built from real DUT ports plus
    # the input/response history owned by the environment.  Values are integer
    # codes matching the bin names above.

    def sample_enq(
        self,
        req_count: int,
        accept_count: int,
        flush_suppress: int,
        overwrite_attempt: int = 0,
    ) -> None:
        self.instances["enq"].sample(
            {
                "enq_req_count": req_count,
                "enq_accept_count": accept_count,
                "enq_flush_suppress": flush_suppress,
                "enq_overwrite_attempt": overwrite_attempt,
            }
        )

    def sample_promote(
        self, promote_count: int, free_fast_available: int, blocked_no_free: int
    ) -> None:
        self.instances["promote"].sample(
            {
                "promote_count": promote_count,
                "free_fast_available": free_fast_available,
                "promote_blocked_no_free": blocked_no_free,
            }
        )

    def sample_issue(
        self, deq_valid: int, issue_source: int, identity_agrees: int
    ) -> None:
        self.instances["issue"].sample(
            {
                "deq_valid": deq_valid,
                "issue_source": issue_source,
                "issue_identity_agrees": identity_agrees,
            }
        )

    def sample_ready(
        self,
        ready_gate: int,
        busytable_conflict: int,
        busytable_gate: int,
        wakeup_match: int = 0,
    ) -> None:
        self.instances["ready"].sample(
            {
                "ready_gate": ready_gate,
                "busytable_conflict": busytable_conflict,
                "busytable_gate": busytable_gate,
                "wakeup_match": wakeup_match,
            }
        )

    def sample_bypass(self, bypass_condition: int, bypass_matches_direct: int) -> None:
        self.instances["bypass"].sample(
            {
                "bypass_condition": bypass_condition,
                "bypass_matches_direct": bypass_matches_direct,
            }
        )

    def sample_resp(
        self, response_kind: int, response_match: int, response_effect: int
    ) -> None:
        self.instances["resp"].sample(
            {
                "response_kind": response_kind,
                "response_match": response_match,
                "response_effect": response_effect,
            }
        )

    def sample_flush(
        self, flush_valid: int, flush_level: int, flush_branch: int, enq_suppressed: int
    ) -> None:
        self.instances["flush"].sample(
            {
                "flush_valid": flush_valid,
                "flush_level": flush_level,
                "flush_branch": flush_branch,
                "flush_enq_suppressed": enq_suppressed,
            }
        )

    def sample_output(
        self,
        valid_num_bucket: int,
        can_accept: int,
        busytable_valid: int,
        busytable_bits: int,
        announce_futype14: int = 0,
    ) -> None:
        self.instances["output"].sample(
            {
                "valid_num_bucket": valid_num_bucket,
                "can_accept": can_accept,
                "busytable_valid": busytable_valid,
                "busytable_bits": busytable_bits,
            }
        )
        self.instances["announce"].sample(
            {"announce_futype14": announce_futype14}
        )

    def sample_reset(self, reset_active: int, post_reset_empty: int) -> None:
        self.instances["reset"].sample(
            {
                "reset_active": reset_active,
                "post_reset_empty": post_reset_empty,
            }
        )

    # -- auxiliary self-check --------------------------------------------------

    def self_check(self) -> dict:
        """Sample the local self-check group and assert structural consistency.

        The self-check group uses ``capture=False`` and therefore never enters
        the formal functional coverage report.  It only verifies that the
        declarations are internally consistent (every checkpoint is covered and
        every cover point has bins).
        """

        gaps = traceability_gaps()
        trace_ok = not gaps["checkpoints_without_group"] and not gaps["unknown_checkpoint_references"]
        bins_ok = all(
            len(point.bins) > 0 for group in FUNCTIONAL_GROUPS for point in group.points
        )
        self.selfcheck.sample(
            {
                "trace_complete": 1 if trace_ok else 0,
                "bins_nonempty": 1 if bins_ok else 0,
            }
        )
        report = self.selfcheck.report()
        assert trace_ok, f"coverage traceability gaps: {gaps}"
        assert bins_ok, "coverage point without bins detected"
        return report

    def report(self) -> dict:
        """Return the declared-group report; a hit is not a comparison."""

        return {
            "trace": TRACE,
            "scenario_status": SCENARIO_STATUS,
            "groups": {
                name: instance.report() for name, instance in self.instances.items()
            },
            "selfcheck": self.selfcheck.report(),
        }


def build_signal_coverage(backend, clock, pins):
    """Create an ``Execution`` that samples the directly observable groups.

    Conformance groups that need input/response history are sampled through
    ``CoverageModel.sample_*`` by the environment monitor instead.
    """

    model = CoverageModel()
    model.bind_signal_groups(clock, pins)
    return Execution(backend, coverage=model.coverage()), model
