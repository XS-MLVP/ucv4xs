"""Functional coverage model and managed sampling for IssueQueueVialu_1.

Sources: ``docs/spec/design/IssueQueueVialu_1.md`` (requirements/checkpoints and
the ``COV-*`` closure criteria) and
``docs/spec/verification/IssueQueueVialu_1.md`` (scenarios and observation
phases).

The bins below are the contract-level classes from ``COV-ENQ``, ``COV-STORAGE``,
``COV-ISSUE``, ``COV-AGE``, ``COV-RESP``, ``COV-FLUSH``, ``COV-BOUNDARY``,
``COV-BYPASS`` and ``COV-RESET``.  They are deliberately *not* an enumeration of
every 5-bit occupancy value or every bypass source index: the accepted closure
criteria require the listed behavioral classes, while arbitrary numeric values
are neither required by the document nor reachable by the planned scenarios.
Every point keeps the exact design checkpoint id in ``description``.

Sampling path: the environment samples each group from the same immutable
``CycleSnapshot`` that the checker receives at one observation point (plus the
independent stimulus metadata for that cycle); ``group.sample`` re-registers the
group with the managed worker so ``RunToffee`` merges the real bin counts.  No
group is bound to an ``Execution`` because this environment advances the single
native clock through ``dut.Step`` (the frozen fixture) rather than an
``Execution``-owned backend.
"""

from toffee import Bin, CoverGroupDef, CoverPointDef


ENQ_ACCEPT = CoverGroupDef(
    "enq_accept",
    (
        CoverPointDef(
            "enq0_valid",
            {"low": Bin.values(0), "high": Bin.values(1)},
            description="C-ENQ-ACCEPT",
        ),
        CoverPointDef(
            "enq1_valid",
            {"low": Bin.values(0), "high": Bin.values(1)},
            description="C-ENQ-ACCEPT",
        ),
    ),
)

TRANSFER_ALLOC = CoverGroupDef(
    "transfer_alloc",
    (
        CoverPointDef(
            "intake_class",
            {"none": Bin.values(0), "single": Bin.values(1), "dual": Bin.values(2)},
            description="C-ALLOC",
        ),
        CoverPointDef(
            "fast_free_class",
            {"free0or1": Bin.values(0), "free2plus": Bin.values(1)},
            description="C-ALLOC",
        ),
        CoverPointDef(
            "stash_hold",
            {"flow": Bin.values(0), "hold": Bin.values(1)},
            description="C-ALLOC",
        ),
    ),
)

ISSUE_SELECT = CoverGroupDef(
    "issue_select",
    (
        CoverPointDef(
            "issue_valid",
            {"not_issued": Bin.values(0), "issued": Bin.values(1)},
            description="C-ISSUE-READY",
        ),
    ),
)

AGE_SELECT = CoverGroupDef(
    "age_select",
    (
        CoverPointDef(
            "selected_activity",
            {"none": Bin.values(0), "selected": Bin.values(1)},
            description="C-AGE",
        ),
        CoverPointDef(
            "selected_rob_band",
            {"idle": Bin.values(0), "low": Bin.values(1), "high": Bin.values(2)},
            description="C-AGE",
        ),
    ),
)

RESPONSE_CONSUME = CoverGroupDef(
    "response_consume",
    (
        CoverPointDef(
            "success_slot",
            {"none": Bin.values(0), "is0": Bin.values(1), "is1": Bin.values(2)},
            description="C-RESP-SUCCESS",
        ),
        CoverPointDef(
            "fail_slot",
            {"none": Bin.values(0), "is0": Bin.values(1), "is1": Bin.values(2)},
            description="C-RESP-FAIL",
        ),
        CoverPointDef(
            "unmatched",
            {"none": Bin.values(0), "unmatched": Bin.values(1)},
            description="C-RESP-UNMATCHED",
        ),
    ),
)

FLUSH_EFFECT = CoverGroupDef(
    "flush_effect",
    (
        CoverPointDef(
            "match_outcome",
            {
                "none": Bin.values(0),
                "hier_hit": Bin.values(1),
                "nonhier_hit": Bin.values(2),
                "miss": Bin.values(3),
                "flush_resp_same": Bin.values(4),
            },
            description="C-FLUSH",
        ),
        CoverPointDef(
            "enq_block",
            {"none": Bin.values(0), "blocked": Bin.values(1), "control": Bin.values(2)},
            description="C-FLUSH-ENQ-BLOCK",
        ),
    ),
)

OCCUPANCY_CAPACITY = CoverGroupDef(
    "occupancy_capacity",
    (
        CoverPointDef(
            "out_valid_num",
            {"occ0": Bin.values(0), "occ_partial": Bin.values(1), "occ16": Bin.values(2)},
            description="C-OCC-COUNT",
        ),
        CoverPointDef(
            "out_can_accept",
            {"low": Bin.values(0), "high": Bin.values(1)},
            description="C-CAPACITY-THRESHOLD",
        ),
    ),
)

BYPASS_BUSYOUT = CoverGroupDef(
    "bypass_busyout",
    (
        CoverPointDef(
            "wakeup_source",
            {
                "none": Bin.values(0),
                "gp": Bin.values(1),
                "fp": Bin.values(2),
                "v0": Bin.values(3),
                "vl": Bin.values(4),
                "vp": Bin.values(5),
                "multiple": Bin.values(6),
            },
            description="C-BYPASS",
        ),
        CoverPointDef(
            "issue_activity",
            {"none": Bin.values(0), "issued": Bin.values(1)},
            description="C-BYPASS",
        ),
        CoverPointDef(
            "busyout_state",
            {"idle": Bin.values(0), "vp_announced": Bin.values(1), "v0_announced": Bin.values(2)},
            description="C-BUSYOUT",
        ),
    ),
)

RESET_RECOVERY = CoverGroupDef(
    "reset_recovery",
    (
        CoverPointDef(
            "reset_phase",
            {"released": Bin.values(0), "asserted": Bin.values(1)},
            description="C-RESET",
        ),
        CoverPointDef(
            "post_reset_occupancy",
            {"cleared": Bin.values(0)},
            description="C-RESET",
        ),
    ),
)

OPEN_CONTRACT = CoverGroupDef(
    "open_contract",
    (
        CoverPointDef(
            "enq_hold",
            {"deferred": Bin.values(0)},
            description="C-ENQ-HOLD",
        ),
        CoverPointDef(
            "flush_issue",
            {"deferred": Bin.values(0)},
            description="C-FLUSH-ISSUE",
        ),
        CoverPointDef(
            "micro_timing",
            {"deferred": Bin.values(0)},
            description="C-MICRO-TIMING",
        ),
    ),
)

FUNCTIONAL_COVERAGE_GROUPS = (
    ENQ_ACCEPT,
    TRANSFER_ALLOC,
    ISSUE_SELECT,
    AGE_SELECT,
    RESPONSE_CONSUME,
    FLUSH_EFFECT,
    OCCUPANCY_CAPACITY,
    BYPASS_BUSYOUT,
    RESET_RECOVERY,
)

AUXILIARY_COVERAGE_GROUPS = (OPEN_CONTRACT,)

ALL_COVERAGE_GROUPS = FUNCTIONAL_COVERAGE_GROUPS + AUXILIARY_COVERAGE_GROUPS

FUNCTIONAL_COVERAGE_DEFS = (
    ("enq_accept", ENQ_ACCEPT),
    ("transfer_alloc", TRANSFER_ALLOC),
    ("issue_select", ISSUE_SELECT),
    ("age_select", AGE_SELECT),
    ("response_consume", RESPONSE_CONSUME),
    ("flush_effect", FLUSH_EFFECT),
    ("occupancy_capacity", OCCUPANCY_CAPACITY),
    ("bypass_busyout", BYPASS_BUSYOUT),
    ("reset_recovery", RESET_RECOVERY),
)

CHECKPOINT_IDS = (
    "C-ENQ-ACCEPT",
    "C-ALLOC",
    "C-ISSUE-READY",
    "C-AGE",
    "C-RESP-SUCCESS",
    "C-RESP-FAIL",
    "C-RESP-UNMATCHED",
    "C-FLUSH",
    "C-FLUSH-ENQ-BLOCK",
    "C-OCC-COUNT",
    "C-CAPACITY-THRESHOLD",
    "C-BYPASS",
    "C-BUSYOUT",
    "C-RESET",
    "C-ENQ-HOLD",
    "C-FLUSH-ISSUE",
    "C-MICRO-TIMING",
)

CHECKPOINT_GROUP_MAP = {
    "C-ENQ-ACCEPT": "IssueQueueVialu_1.enq_accept",
    "C-ALLOC": "IssueQueueVialu_1.transfer_alloc",
    "C-ISSUE-READY": "IssueQueueVialu_1.issue_select",
    "C-AGE": "IssueQueueVialu_1.age_select",
    "C-RESP-SUCCESS": "IssueQueueVialu_1.response_consume.success_slot",
    "C-RESP-FAIL": "IssueQueueVialu_1.response_consume.fail_slot",
    "C-RESP-UNMATCHED": "IssueQueueVialu_1.response_consume.unmatched",
    "C-FLUSH": "IssueQueueVialu_1.flush_effect.match_outcome",
    "C-FLUSH-ENQ-BLOCK": "IssueQueueVialu_1.flush_effect.enq_block",
    "C-OCC-COUNT": "IssueQueueVialu_1.occupancy_capacity.out_valid_num",
    "C-CAPACITY-THRESHOLD": "IssueQueueVialu_1.occupancy_capacity.out_can_accept",
    "C-BYPASS": "IssueQueueVialu_1.bypass_busyout",
    "C-BUSYOUT": "IssueQueueVialu_1.bypass_busyout.busyout_state",
    "C-RESET": "IssueQueueVialu_1.reset_recovery",
    "C-ENQ-HOLD": "open_contract.enq_hold",
    "C-FLUSH-ISSUE": "open_contract.flush_issue",
    "C-MICRO-TIMING": "open_contract.micro_timing",
}

CHECKPOINT_SAMPLING_ENTRY = {
    "C-ENQ-ACCEPT": "FunctionalCoverage.record_cycle:IssueQueueVialu_1.enq_accept",
    "C-ALLOC": "FunctionalCoverage.record_cycle:IssueQueueVialu_1.transfer_alloc",
    "C-ISSUE-READY": "FunctionalCoverage.record_cycle:IssueQueueVialu_1.issue_select",
    "C-AGE": "FunctionalCoverage.record_cycle:IssueQueueVialu_1.age_select",
    "C-RESP-SUCCESS": "FunctionalCoverage.record_cycle:IssueQueueVialu_1.response_consume.success_slot",
    "C-RESP-FAIL": "FunctionalCoverage.record_cycle:IssueQueueVialu_1.response_consume.fail_slot",
    "C-RESP-UNMATCHED": "FunctionalCoverage.record_cycle:IssueQueueVialu_1.response_consume.unmatched",
    "C-FLUSH": "FunctionalCoverage.record_cycle:IssueQueueVialu_1.flush_effect.match_outcome",
    "C-FLUSH-ENQ-BLOCK": "FunctionalCoverage.record_cycle:IssueQueueVialu_1.flush_effect.enq_block",
    "C-OCC-COUNT": "FunctionalCoverage.record_cycle:IssueQueueVialu_1.occupancy_capacity.out_valid_num",
    "C-CAPACITY-THRESHOLD": "FunctionalCoverage.record_cycle:IssueQueueVialu_1.occupancy_capacity.out_can_accept",
    "C-BYPASS": "FunctionalCoverage.record_cycle:IssueQueueVialu_1.bypass_busyout",
    "C-BUSYOUT": "FunctionalCoverage.record_cycle:IssueQueueVialu_1.bypass_busyout.busyout_state",
    "C-RESET": "FunctionalCoverage.record_reset:IssueQueueVialu_1.reset_recovery",
    "C-ENQ-HOLD": "deferred:OPEN-ENV-01",
    "C-FLUSH-ISSUE": "deferred:OPEN-FLUSH-ISSUE-01",
    "C-MICRO-TIMING": "deferred:OPEN-MICRO-01",
}

_WAKEUP_BANK_CLASS = {
    "gpWbVec": 1,
    "fpWbVec": 2,
    "v0WbVec": 3,
    "vlWb0Vec": 4,
    "vpWbM3Vec": 5,
}


def _wakeup_class(wakeups) -> int:
    active = [wakeup for wakeup in wakeups if getattr(wakeup, "wen", 1)]
    if not active:
        return 0
    if len(active) > 1:
        return 6
    return _WAKEUP_BANK_CLASS.get(active[0].group, 0)


def _busyout_state(post) -> int:
    if int(post.busy_out["vp._valid"]):
        return 1
    if int(post.busy_out["v0._valid"]):
        return 2
    return 0


def _response_outcome(response, pre, post, meta) -> tuple[int, int, int]:
    if response is None or not response.is_active():
        return 0, 0, 0
    if meta is not None and meta.get("response_consumed") is not None:
        slot = int(meta.get("response_slot", 0)) + 1
        success = bool(meta.get("response_success"))
        if meta["response_consumed"]:
            return (slot, 0, 0) if success else (0, slot, 0)
        return 0, 0, 1
    if int(post.status["validNum"]) < int(pre.status["validNum"]):
        slot = 2 if response.is1_success else 1
        return slot, 0, 0
    if int(post.issue["valid"]) > int(pre.issue["valid"]):
        slot = 2 if response.is1_fail else 1
        return 0, slot, 0
    return 0, 0, 1


def _flush_outcome(flush_level, response, enq_active, success_slot, pre, post):
    if flush_level is None:
        return 0, (2 if enq_active else 0)
    delta = int(pre.status["validNum"]) - int(post.status["validNum"])
    response_success = (
        response is not None and response.is_active() and success_slot != 0
    )
    if int(flush_level) == 1:
        if response_success and delta >= 1:
            match = 4
        elif delta > 0:
            match = 1
        else:
            match = 3
    else:
        match = 2 if delta > 0 else 3
    return match, (1 if enq_active else 0)


class FunctionalCoverage:
    """Own the formal groups and sample them from one real cycle snapshot."""

    def __init__(self):
        self.groups = {
            name: definition.instantiate(f"IssueQueueVialu_1.{name}")
            for name, definition in FUNCTIONAL_COVERAGE_DEFS
        }

    def record_cycle(
        self,
        *,
        enq0_valid,
        enq1_valid,
        flush_level,
        response,
        wakeups,
        pre,
        post,
        meta,
    ):
        e0 = 1 if enq0_valid else 0
        e1 = 1 if enq1_valid else 0
        intake = e0 + e1
        can_accept = int(post.status["canAccept"])
        issue_valid = int(pre.issue["valid"])

        self.groups["enq_accept"].sample({"enq0_valid": e0, "enq1_valid": e1})
        self.groups["transfer_alloc"].sample(
            {
                "intake_class": intake,
                "fast_free_class": can_accept,
                "stash_hold": 1 if intake and not can_accept else 0,
            }
        )
        self.groups["issue_select"].sample({"issue_valid": issue_valid})
        if issue_valid:
            rob_value = int(pre.issue["bits_robIdx_value"])
            rob_band = 2 if rob_value >= 0x40 else 1
        else:
            rob_band = 0
        self.groups["age_select"].sample(
            {"selected_activity": issue_valid, "selected_rob_band": rob_band}
        )

        success_slot, fail_slot, unmatched = _response_outcome(
            response, pre, post, meta
        )
        self.groups["response_consume"].sample(
            {
                "success_slot": success_slot,
                "fail_slot": fail_slot,
                "unmatched": unmatched,
            }
        )

        match_outcome, enq_block = _flush_outcome(
            flush_level, response, bool(intake), success_slot, pre, post
        )
        self.groups["flush_effect"].sample(
            {"match_outcome": match_outcome, "enq_block": enq_block}
        )

        occupancy = int(post.status["validNum"])
        occupancy_class = 0 if occupancy == 0 else (2 if occupancy == 16 else 1)
        self.groups["occupancy_capacity"].sample(
            {"out_valid_num": occupancy_class, "out_can_accept": can_accept}
        )

        self.groups["bypass_busyout"].sample(
            {
                "wakeup_source": _wakeup_class(wakeups),
                "issue_activity": issue_valid,
                "busyout_state": _busyout_state(post),
            }
        )

    def record_reset(self, *, asserted, post):
        occupancy = int(post.status["validNum"])
        self.groups["reset_recovery"].sample(
            {
                "reset_phase": 1 if asserted else 0,
                "post_reset_occupancy": 0 if occupancy == 0 else 1,
            }
        )
