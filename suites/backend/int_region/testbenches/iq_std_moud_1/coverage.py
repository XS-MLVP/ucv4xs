"""Functional coverage definitions for IssueQueueStdMoud_1.

The groups count observed DUT situations. They do not replace the independent
expected-value checks performed by the scoreboard/checker.
"""

from dataclasses import dataclass

from toffee import Bin, CoverGroup, CoverGroupDef, CoverPointDef


ADMIT_GROUP = CoverGroupDef(
    "admit",
    (
        CoverPointDef(
            "reset_state",
            {"reset": Bin.values(0), "active": Bin.values(1)},
            description="[CK-RESET] Observed reset or released state",
        ),
        CoverPointDef(
            "accept_width",
            {
                "none": Bin.values(0),
                "single": Bin.values(1),
                "dual": Bin.values(2),
            },
            description="[CK-ENQ-ACCEPT] Number of ports accepted on an edge",
        ),
        CoverPointDef(
            "block_reason",
            {
                "none": Bin.values(0),
                "flush": Bin.values(1),
                "not_ready": Bin.values(2),
            },
            description="[CK-ENQ-ACCEPT] Reason a valid offer was not accepted",
        ),
        CoverPointDef(
            "occupancy",
            {"partial": Bin.values(0), "full": Bin.values(1)},
            description="[CK-CAPACITY] Queue occupancy reached partial or full",
        ),
    ),
    description="Enqueue admission, reset, and capacity observations",
)


PAYLOAD_GROUP = CoverGroupDef(
    "payload",
    (
        CoverPointDef(
            "fu_kind",
            {"stu": Bin.values(0), "mou": Bin.values(1)},
            description="[CK-PAYLOAD] Observed legal fuType class",
        ),
        CoverPointDef(
            "rob_flag",
            {"wrap0": Bin.values(0), "wrap1": Bin.values(1)},
            description="[CK-PAYLOAD] Observed ROB wrap flag on an issued item",
        ),
        CoverPointDef(
            "sqidx_flags",
            {
                "none": Bin.values(0),
                "first": Bin.values(1),
                "second": Bin.values(2),
                "both": Bin.values(3),
            },
            description="[CK-PAYLOAD, CK-LRQ-WAKEUP] Observed sqIdx flag pair",
        ),
        CoverPointDef(
            "lrq_wakeup",
            {"idle": Bin.values(0), "valid": Bin.values(1)},
            description="[CK-LRQ-WAKEUP] Observed LRQ wakeup valid bit",
        ),
    ),
    description="Issued payload and LRQ wakeup observations",
)


SOURCE_GROUP = CoverGroupDef(
    "source",
    (
        CoverPointDef(
            "src_ready",
            {"busy": Bin.values(0), "ready": Bin.values(1)},
            description="[CK-SOURCE-GATE] Observed source readiness before selection",
        ),
        CoverPointDef(
            "wakeup_kind",
            {"none": Bin.values(0), "wb": Bin.values(1), "iq": Bin.values(2)},
            description="[CK-WAKEUP] Observed wakeup source class affecting the item",
        ),
        CoverPointDef(
            "cancel_kind",
            {"none": Bin.values(0), "load": Bin.values(1)},
            description="[CK-CANCEL-LOAD] Observed load-cancel activity",
        ),
    ),
    description="Source readiness, wakeup, and cancellation observations",
)


SELECT_GROUP = CoverGroupDef(
    "select",
    (
        CoverPointDef(
            "deq_valid",
            {"idle": Bin.values(0), "issue": Bin.values(1)},
            description="[CK-ISSUE-ONCE] Observed dequeue valid per cycle",
        ),
        CoverPointDef(
            "selected_tier",
            {"enq": Bin.values(0), "simp": Bin.values(1), "comp": Bin.values(2)},
            description="[CK-ORDER] Storage tier selected for an issue",
        ),
        CoverPointDef(
            "response_kind",
            {
                "none": Bin.values(0),
                "og0_fail": Bin.values(1),
                "s0_fail": Bin.values(2),
                "s1_fail": Bin.values(3),
                "final_success": Bin.values(4),
            },
            description="[CK-RESPONSE-RETRY] Response class applied to an issued item",
        ),
        CoverPointDef(
            "flush_result",
            {"no_match": Bin.values(0), "match": Bin.values(1)},
            description="[CK-FLUSH-MATCH] Observed flush match against an in-flight item",
        ),
    ),
    description="Selection, response, flush, and issue-once observations",
)


COVERAGE_DEFS = {
    "admit": ADMIT_GROUP,
    "payload": PAYLOAD_GROUP,
    "source": SOURCE_GROUP,
    "select": SELECT_GROUP,
}


@dataclass
class IssueQueueCoverage:
    """Formal coverage instances owned by one test environment."""

    admit: CoverGroup
    payload: CoverGroup
    source: CoverGroup
    select: CoverGroup

    def instances(self) -> tuple[CoverGroup, ...]:
        return (self.admit, self.payload, self.source, self.select)

    def sample_admit(
        self,
        *,
        reset_state: int,
        accept_width: int,
        block_reason: int,
        occupancy: int,
    ) -> None:
        self.admit.sample(
            {
                "reset_state": reset_state,
                "accept_width": accept_width,
                "block_reason": block_reason,
                "occupancy": occupancy,
            }
        )

    def sample_payload(
        self,
        *,
        fu_kind: int,
        rob_flag: int,
        sqidx_flags: int,
        lrq_wakeup: int,
    ) -> None:
        self.payload.sample(
            {
                "fu_kind": fu_kind,
                "rob_flag": rob_flag,
                "sqidx_flags": sqidx_flags,
                "lrq_wakeup": lrq_wakeup,
            }
        )

    def sample_source(
        self,
        *,
        src_ready: int,
        wakeup_kind: int,
        cancel_kind: int,
    ) -> None:
        self.source.sample(
            {
                "src_ready": src_ready,
                "wakeup_kind": wakeup_kind,
                "cancel_kind": cancel_kind,
            }
        )

    def sample_select(
        self,
        *,
        deq_valid: int,
        selected_tier: int,
        response_kind: int,
        flush_result: int,
    ) -> None:
        self.select.sample(
            {
                "deq_valid": deq_valid,
                "selected_tier": selected_tier,
                "response_kind": response_kind,
                "flush_result": flush_result,
            }
        )

    def sample_lrq_idle(self) -> None:
        """Sample an observed idle LRQ cycle without inventing payload bins."""
        self.payload.sample(
            {
                "fu_kind": 9,
                "rob_flag": 9,
                "sqidx_flags": 9,
                "lrq_wakeup": 0,
            }
        )

    def sample_select_idle(self) -> None:
        """Sample an observed idle dequeue cycle without inventing other bins."""
        self.select.sample(
            {
                "deq_valid": 0,
                "selected_tier": 9,
                "response_kind": 9,
                "flush_result": 9,
            }
        )

    def sample_select_response(self, response_kind: int) -> None:
        """Sample one observed response class without inventing issue bins."""
        self.select.sample(
            {
                "deq_valid": 9,
                "selected_tier": 9,
                "response_kind": response_kind,
                "flush_result": 9,
            }
        )

    def sample_select_flush(self, flush_result: int) -> None:
        """Sample one observed flush result without inventing issue bins."""
        self.select.sample(
            {
                "deq_valid": 9,
                "selected_tier": 9,
                "response_kind": 9,
                "flush_result": flush_result,
            }
        )


def create_coverage() -> IssueQueueCoverage:
    """Instantiate fresh formal coverage groups for one test run."""
    return IssueQueueCoverage(
        admit=ADMIT_GROUP.instantiate("issuequeue.admit"),
        payload=PAYLOAD_GROUP.instantiate("issuequeue.payload"),
        source=SOURCE_GROUP.instantiate("issuequeue.source"),
        select=SELECT_GROUP.instantiate("issuequeue.select"),
    )
