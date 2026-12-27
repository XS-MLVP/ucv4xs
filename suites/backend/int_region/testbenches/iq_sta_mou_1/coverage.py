
"""Functional coverage model for IssueQueueStaMou_1.

The groups are manually sampled by the test environment after the same
observable event is compared.  Descriptions are the traceability source for
checkpoint IDs; a hit only means the class was observed, not that it passed.
"""

from collections.abc import Mapping
from typing import Any

from toffee import Bin, CoverGroupDef, CoverPointDef


def _group(name: str, *points: CoverPointDef) -> CoverGroupDef:
    return CoverGroupDef(name, tuple(points), goal=100.0)


RESET_GROUP = _group(
    "iq_stamou.reset",
    CoverPointDef(
        "phase",
        {
            "during": Bin.values("during"),
            "released_quiet": Bin.values("released_quiet"),
            "recovered": Bin.values("recovered"),
        },
        source="phase",
        description="[CK-RESET] reset high quiet, released quiet, and post-reset recovery",
    ),
)

ENQUEUE_GROUP = _group(
    "iq_stamou.enqueue",
    CoverPointDef(
        "accepted_channel",
        {
            "enq0": Bin.values("enq0"),
            "enq1": Bin.values("enq1"),
            "dual": Bin.values("dual"),
        },
        source="accepted_channel",
        description="[CK-ENQ] accepted enqueue channel equivalence classes",
    ),
    CoverPointDef(
        "capacity_state",
        {
            "space": Bin.values("space"),
            "full_backpressure": Bin.values("full_backpressure"),
            "recovered": Bin.values("recovered"),
        },
        source="capacity_state",
        description="[CK-ENQ] capacity, backpressure, and release/retry outcomes",
    ),
)

ELIGIBILITY_GROUP = _group(
    "iq_stamou.eligibility",
    CoverPointDef(
        "outcome",
        {
            "ready_issued": Bin.values("ready_issued"),
            "blocked": Bin.values("blocked"),
            "wakeup_bypass": Bin.values("wakeup_bypass"),
            "cancelled": Bin.values("cancelled"),
        },
        source="outcome",
        description="[CK-ELIG] ready, blocked, wakeup-bypass, and cancelled eligibility outcomes",
    ),
)

ARBITRATION_GROUP = _group(
    "iq_stamou.arbitration",
    CoverPointDef(
        "winner",
        {
            "comp_over_simp": Bin.values("comp_over_simp"),
            "simp_over_enq": Bin.values("simp_over_enq"),
            "older_first": Bin.values("older_first"),
        },
        source="winner",
        description="[CK-ARB] distinguished cross-region and within-region arbitration winners",
    ),
)

PAYLOAD_GROUP = _group(
    "iq_stamou.payload",
    CoverPointDef(
        "op_kind",
        {
            "stu_full": Bin.values("stu_full"),
            "mou_full": Bin.values("mou_full"),
        },
        source="op_kind",
        description="[CK-PAYLOAD] Stu and Mou payload preservation",
    ),
)

OUTPUT_GROUP = _group(
    "iq_stamou.output",
    CoverPointDef(
        "phase",
        {
            "registered_valid": Bin.values("registered_valid"),
            "consecutive_valid": Bin.values("consecutive_valid"),
        },
        source="phase",
        description="[CK-ISSUE-OUTPUT] registered single and consecutive output phases",
    ),
)

RESPONSE_GROUP = _group(
    "iq_stamou.response",
    CoverPointDef(
        "outcome",
        {
            "og0_failed": Bin.values("og0_failed"),
            "s0_failed": Bin.values("s0_failed"),
            "s2_failed": Bin.values("s2_failed"),
            "s2_success": Bin.values("s2_success"),
        },
        source="outcome",
        description="[CK-ISSUE-RESP] failure retry and final-success completion outcomes",
    ),
)

WAKEUP_GROUP = _group(
    "iq_stamou.wakeup",
    CoverPointDef(
        "event",
        {
            "wb_match": Bin.values("wb_match"),
            "iq_match": Bin.values("iq_match"),
            "mismatch": Bin.values("mismatch"),
            "og0_cancel": Bin.values("og0_cancel"),
            "load_cancel": Bin.values("load_cancel"),
        },
        source="event",
        description="[CK-WAKEUP] WB/IQ match, mismatch, zero-latency cancel, and load-cancel classes",
    ),
)

FLUSH_GROUP = _group(
    "iq_stamou.flush",
    CoverPointDef(
        "event",
        {
            "flush_blocks_enq": Bin.values("flush_blocks_enq"),
            "flush_clears": Bin.values("flush_clears"),
        },
        source="event",
        description="[CK-FLUSH] flush blocking enqueue and clearing in-flight issue",
    ),
)

LRQ_GROUP = _group(
    "iq_stamou.lrq",
    CoverPointDef(
        "outcome",
        {
            "fire_wakeup": Bin.values("fire_wakeup"),
            "quiet_no_fire": Bin.values("quiet_no_fire"),
        },
        source="outcome",
        description="[CK-LRQ-WAKEUP] LRQ handoff and quiet non-fire outcomes",
    ),
)

VALID_COUNT_GROUP = _group(
    "iq_stamou.valid_count",
    CoverPointDef(
        "event",
        {
            "empty_zero": Bin.values("empty_zero"),
            "enqueued": Bin.values("enqueued"),
            "issued_1_3": Bin.values("issued_1_3"),
            "recovered": Bin.values("recovered"),
        },
        source="event",
        description="[CK-VALID-COUNT] empty, enqueue, 1..3 issued, and recovered balance states",
    ),
)

COVERAGE_GROUPS = {
    "reset": RESET_GROUP,
    "enqueue": ENQUEUE_GROUP,
    "eligibility": ELIGIBILITY_GROUP,
    "arbitration": ARBITRATION_GROUP,
    "payload": PAYLOAD_GROUP,
    "output": OUTPUT_GROUP,
    "response": RESPONSE_GROUP,
    "wakeup": WAKEUP_GROUP,
    "flush": FLUSH_GROUP,
    "lrq": LRQ_GROUP,
    "valid_count": VALID_COUNT_GROUP,
}


def instantiate_coverage() -> dict[str, object]:
    """Create one mutable coverage instance per formal group."""
    return {
        key: definition.instantiate(f"IssueQueueStaMou_1.{key}")
        for key, definition in COVERAGE_GROUPS.items()
    }


class FunctionalCoverage:
    """Manual sampling entry used by the transaction consumer after comparison."""

    def __init__(self) -> None:
        self.reset = RESET_GROUP.instantiate("IssueQueueStaMou_1.reset")
        self.enqueue = ENQUEUE_GROUP.instantiate("IssueQueueStaMou_1.enqueue")
        self.eligibility = ELIGIBILITY_GROUP.instantiate("IssueQueueStaMou_1.eligibility")
        self.arbitration = ARBITRATION_GROUP.instantiate("IssueQueueStaMou_1.arbitration")
        self.payload = PAYLOAD_GROUP.instantiate("IssueQueueStaMou_1.payload")
        self.output = OUTPUT_GROUP.instantiate("IssueQueueStaMou_1.output")
        self.response = RESPONSE_GROUP.instantiate("IssueQueueStaMou_1.response")
        self.wakeup = WAKEUP_GROUP.instantiate("IssueQueueStaMou_1.wakeup")
        self.flush = FLUSH_GROUP.instantiate("IssueQueueStaMou_1.flush")
        self.lrq = LRQ_GROUP.instantiate("IssueQueueStaMou_1.lrq")
        self.valid_count = VALID_COUNT_GROUP.instantiate("IssueQueueStaMou_1.valid_count")
        self.groups = {
            "reset": self.reset,
            "enqueue": self.enqueue,
            "eligibility": self.eligibility,
            "arbitration": self.arbitration,
            "payload": self.payload,
            "output": self.output,
            "response": self.response,
            "wakeup": self.wakeup,
            "flush": self.flush,
            "lrq": self.lrq,
            "valid_count": self.valid_count,
        }

    def sample_checked(
        self,
        group: str,
        values: Mapping[str, Any],
        *,
        metadata: Mapping[str, Any] | None = None,
    ) -> object:
        """Record a classified outcome only after its checkpoint comparison ran."""
        sample = dict(values)
        if group == "reset":
            return self.reset.sample(sample, metadata=metadata, details=False)
        if group == "enqueue":
            return self.enqueue.sample(sample, metadata=metadata, details=False)
        if group == "eligibility":
            return self.eligibility.sample(sample, metadata=metadata, details=False)
        if group == "arbitration":
            return self.arbitration.sample(sample, metadata=metadata, details=False)
        if group == "payload":
            return self.payload.sample(sample, metadata=metadata, details=False)
        if group == "output":
            return self.output.sample(sample, metadata=metadata, details=False)
        if group == "response":
            return self.response.sample(sample, metadata=metadata, details=False)
        if group == "wakeup":
            return self.wakeup.sample(sample, metadata=metadata, details=False)
        if group == "flush":
            return self.flush.sample(sample, metadata=metadata, details=False)
        if group == "lrq":
            return self.lrq.sample(sample, metadata=metadata, details=False)
        if group == "valid_count":
            return self.valid_count.sample(sample, metadata=metadata, details=False)
        raise KeyError(f"unknown coverage group: {group}")


__all__ = [
    "COVERAGE_GROUPS",
    "FunctionalCoverage",
    "RESET_GROUP",
    "ENQUEUE_GROUP",
    "ELIGIBILITY_GROUP",
    "ARBITRATION_GROUP",
    "PAYLOAD_GROUP",
    "OUTPUT_GROUP",
    "RESPONSE_GROUP",
    "WAKEUP_GROUP",
    "FLUSH_GROUP",
    "LRQ_GROUP",
    "VALID_COUNT_GROUP",
    "instantiate_coverage",
]
