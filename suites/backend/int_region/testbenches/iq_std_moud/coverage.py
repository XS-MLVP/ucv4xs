"""Functional coverage declarations for the IssueQueueStdMoud testbench."""

from toffee import Bin, CoverGroupDef, CoverPointDef


IDENTITY_GROUP_DEF = CoverGroupDef(
    "identity",
    (
        CoverPointDef(
            "instance_matches",
            {"match": Bin.values(1)},
            description="[CK-IDENTITY] built native DUT identity matches the registered top",
        ),
    ),
    description="Native build and instance identity coverage.",
)

ENQUEUE_GROUP_DEF = CoverGroupDef(
    "enqueue",
    (
        CoverPointDef(
            "ready_state",
            {"blocked": Bin.values(0), "ready": Bin.values(1)},
            description="[CK-RESET, CK-ENQ-READY] sampled shared ready after a rising edge",
        ),
        CoverPointDef(
            "accepted_channel",
            {
                "none": Bin.values(0),
                "enq0_only": Bin.values(1),
                "enq1_only": Bin.values(2),
                "dual": Bin.values(3),
            },
            description="[CK-ENQ-ACCEPT] accepted channel mask from valid-and-ready snapshots",
        ),
    ),
    description="Reset, shared-ready, and enqueue acceptance coverage.",
)

ISSUE_GROUP_DEF = CoverGroupDef(
    "issue",
    (
        CoverPointDef(
            "fu_type_class",
            {"stu": Bin.values(17), "mou": Bin.values(18)},
            description="[CK-ISSUE-ELIGIBLE] observed legal store-data fuType class on deqDelay",
        ),
        CoverPointDef(
            "source_origin",
            {"initial_ready": Bin.values(0), "wakeup_match": Bin.values(1)},
            description="[CK-SOURCE-READY] independent history records how the source became ready",
        ),
        CoverPointDef(
            "order_decision",
            {"oldest_ready": Bin.values(0), "skip_blocked": Bin.values(1)},
            description="[CK-ORDER] independent age model classifies each selected entry",
        ),
        CoverPointDef(
            "source_kind",
            {"zero": Bin.values(0), "imm": Bin.values(4), "reg": Bin.values(8)},
            description="[CK-PAYLOAD] observed deq source-kind field compared with accepted input",
        ),
        CoverPointDef(
            "lrq_event",
            {"wakeup": Bin.values(1)},
            description="[CK-WAKEUP-LRQ] sampled wakeupToLRQ valid on a real emission phase",
        ),
    ),
    description="Eligibility, source readiness, age order, payload, and LRQ coverage.",
)

FLUSH_GROUP_DEF = CoverGroupDef(
    "flush",
    (
        CoverPointDef(
            "flush_result",
            {
                "cancel_match": Bin.values(0),
                "unrelated_survives": Bin.values(1),
            },
            description="[CK-FLUSH] independent identity classification after flush",
        ),
    ),
    description="Flush cancellation and unrelated survivor coverage.",
)

RESPONSE_GROUP_DEF = CoverGroupDef(
    "response",
    (
        CoverPointDef(
            "response_exit",
            {
                "no_terminal": Bin.values(0),
                "failed_retry": Bin.values(1),
                "final_success": Bin.values(2),
            },
            description="[CK-RESPONSE] compared behavior after each response outcome",
        ),
    ),
    description="No-terminal, failed-retry, and final-success coverage.",
)

CANCEL_GROUP_DEF = CoverGroupDef(
    "cancel",
    (
        CoverPointDef(
            "cancel_control",
            {"no_cancel": Bin.values(0), "unrelated_cancel": Bin.values(1)},
            description="[CK-CANCEL] active control cases without an unconfirmed matched-cancel encoding",
        ),
    ),
    description="Active cancel-control coverage.",
)

IDENTITY_COVERAGE = IDENTITY_GROUP_DEF.instantiate("iq_std.instance")
ENQUEUE_COVERAGE = ENQUEUE_GROUP_DEF.instantiate("iq_std.enqueue")
ISSUE_COVERAGE = ISSUE_GROUP_DEF.instantiate("iq_std.issue")
FLUSH_COVERAGE = FLUSH_GROUP_DEF.instantiate("iq_std.flush")
RESPONSE_COVERAGE = RESPONSE_GROUP_DEF.instantiate("iq_std.response")
CANCEL_COVERAGE = CANCEL_GROUP_DEF.instantiate("iq_std.cancel")


def sample_identity(matches: bool) -> None:
    """Record whether the native instance matches the registered build identity."""
    IDENTITY_COVERAGE.sample({"instance_matches": int(matches)})


def sample_enqueue(ready: int, accepted_mask: int) -> None:
    """Record one rising-edge ready snapshot and the accepted channel mask."""
    ENQUEUE_COVERAGE.sample(
        {"ready_state": int(ready), "accepted_channel": int(accepted_mask)}
    )


def sample_issue(
    fu_type_class: int,
    source_origin: int,
    order_decision: int,
    source_kind: int,
    lrq_event: int,
) -> None:
    """Record one compared emission snapshot using transaction classifications."""
    ISSUE_COVERAGE.sample(
        {
            "fu_type_class": int(fu_type_class),
            "source_origin": int(source_origin),
            "order_decision": int(order_decision),
            "source_kind": int(source_kind),
            "lrq_event": int(lrq_event),
        }
    )


def sample_flush(canceled: bool) -> None:
    """Record a compared flush match or unrelated survivor result."""
    FLUSH_COVERAGE.sample({"flush_result": 0 if canceled else 1})


def sample_response_exit(kind: int) -> None:
    """Record no-terminal, failed-retry, or final-success behavior."""
    RESPONSE_COVERAGE.sample({"response_exit": int(kind)})


def sample_cancel_control(has_unrelated_cancel: bool) -> None:
    """Record an active no-cancel or unrelated-cancel control observation."""
    CANCEL_COVERAGE.sample({"cancel_control": int(has_unrelated_cancel)})
