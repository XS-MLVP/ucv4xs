"""Functional coverage for IssueQueueStaMou.

The groups are sampled from immutable observations produced by the transaction
environment and tests.  They intentionally describe observed/checked behavior,
not pin activity alone.
"""

from toffee import Bin, CoverGroupDef, CoverPointDef, CrossDef


ACCEPT_COVERAGE = CoverGroupDef(
    "IssueQueueStaMou.accept",
    (
        CoverPointDef(
            "reset_result",
            {"cleared": Bin.values(1)},
            description="[CK-RESET] sampled reset result was cleared",
        ),
        CoverPointDef(
            "enqueue_mode",
            {"stalled": Bin.values(0), "single": Bin.values(1), "dual": Bin.values(2)},
            description="[CK-ENQ] accepted enqueue count in the sampled cycle",
        ),
        CoverPointDef(
            "payload_kind",
            {"stu": Bin.values(0), "mou": Bin.values(1)},
            description="[CK-PAYLOAD] audited supported fuType class",
        ),
    ),
    (
        CrossDef(
            "enqueue_payload_combo",
            ("enqueue_mode", "payload_kind"),
            include=(
                ("single", "stu"),
                ("single", "mou"),
                ("dual", "stu"),
                ("dual", "mou"),
            ),
            description="[CK-ENQ, CK-PAYLOAD] accepted width and payload class",
        ),
    ),
)


ELIGIBILITY_COVERAGE = CoverGroupDef(
    "IssueQueueStaMou.eligibility",
    (
        CoverPointDef(
            "source_state",
            {"busy": Bin.values(0), "ready": Bin.values(1)},
            description="[CK-DEPENDENCY] observed source-state class",
        ),
        CoverPointDef(
            "fu_supported",
            {"other": Bin.values(0), "stu_mou": Bin.values(1)},
            description="[CK-DEPENDENCY] observed fuType acceptance class",
        ),
        CoverPointDef(
            "wakeup_match",
            {"mismatch": Bin.values(0), "match": Bin.values(1)},
            description="[CK-WAKEUP] WB wakeup matched the waiting source",
        ),
    ),
    (
        CrossDef(
            "dependency_fu_combo",
            ("source_state", "fu_supported"),
            include=(
                ("busy", "stu_mou"),
                ("ready", "stu_mou"),
                ("ready", "other"),
            ),
            description="[CK-DEPENDENCY] dependency state combined with supported fuType",
        ),
    ),
)


ISSUE_COVERAGE = CoverGroupDef(
    "IssueQueueStaMou.issue",
    (
        CoverPointDef(
            "arbitration_width",
            {"one": Bin.values(1)},
            description="[CK-ARB] observed single dequeue selection width",
        ),
        CoverPointDef(
            "identity_reuse",
            {"unique": Bin.values(1)},
            description="[CK-ARB] communicated identity was not previously issued",
        ),
        CoverPointDef(
            "downstream_ready",
            {"not_ready": Bin.values(0), "ready": Bin.values(1)},
            description="[CK-DEQ-HANDSHAKE] downstream ready sampled with valid",
        ),
        CoverPointDef(
            "lrq_notification",
            {"suppressed": Bin.values(0), "fired": Bin.values(1)},
            description="[CK-DEQ-HANDSHAKE] LRQ wakeup result following dequeue handshake",
        ),
    ),
    (
        CrossDef(
            "deq_lrq_combo",
            ("downstream_ready", "lrq_notification"),
            include=(("ready", "fired"), ("not_ready", "suppressed")),
            description="[CK-DEQ-HANDSHAKE] valid/ready consumption paired with LRQ result",
        ),
    ),
)


EXCEPTION_STATUS_COVERAGE = CoverGroupDef(
    "IssueQueueStaMou.exception_status",
    (
        CoverPointDef(
            "flush_result",
            {"none": Bin.values(0), "partial": Bin.values(1)},
            description="[CK-FLUSH] selective flush removed covered and retained control",
        ),
        CoverPointDef(
            "cancel_effect",
            {"no_duplicate": Bin.values(1)},
            description="[CK-CANCEL] cancellation caused no unauthorized repeated dequeue",
        ),
        CoverPointDef(
            "valid_count",
            {"zero": Bin.values(0), "nonzero": Bin.values(1)},
            description="[CK-STATUS] observed validCntDeqVec class",
        ),
    ),
)


COVERAGE_DEFS = (
    ACCEPT_COVERAGE,
    ELIGIBILITY_COVERAGE,
    ISSUE_COVERAGE,
    EXCEPTION_STATUS_COVERAGE,
)


def build_coverage_groups(run_id: str | None = None):
    """Create fresh formal coverage instances for the active execution."""
    return (
        ACCEPT_COVERAGE.instantiate("accept", run_id=run_id),
        ELIGIBILITY_COVERAGE.instantiate("eligibility", run_id=run_id),
        ISSUE_COVERAGE.instantiate("issue", run_id=run_id),
        EXCEPTION_STATUS_COVERAGE.instantiate("exception_status", run_id=run_id),
    )


class FunctionalCoverage:
    """Sampling facade used by the transaction environment and tests.

    Values are derived from immutable snapshots after a real DUT observation.
    Unspecified/observational buckets are represented by -1 and do not satisfy
    any declared functional bin.
    """

    def __init__(self, run_id: str | None = None):
        (
            self.accept,
            self.eligibility,
            self.issue_group,
            self.exception_status,
        ) = build_coverage_groups(run_id)

    def sample_accept(
        self,
        *,
        reset_cleared: bool = False,
        accepted_count: int = 0,
        payload_kind: int | None = None,
    ) -> None:
        self.accept.sample(
            {
                "reset_result": int(reset_cleared),
                "enqueue_mode": accepted_count,
                "payload_kind": -1 if payload_kind is None else payload_kind,
            }
        )

    def sample_eligibility(
        self,
        *,
        source_ready: bool,
        fu_supported: bool,
        wakeup_match: bool | None = None,
    ) -> None:
        self.eligibility.sample(
            {
                "source_state": int(source_ready),
                "fu_supported": int(fu_supported),
                "wakeup_match": -1 if wakeup_match is None else int(wakeup_match),
            }
        )

    def sample_issue(
        self,
        *,
        issued_count: int = 1,
        unique_identity: bool = True,
        downstream_ready: bool,
        lrq_fired: bool,
    ) -> None:
        self.issue_group.sample(
            {
                "arbitration_width": issued_count,
                "identity_reuse": int(unique_identity),
                "downstream_ready": int(downstream_ready),
                "lrq_notification": int(lrq_fired),
            }
        )

    def sample_exception_status(
        self,
        *,
        flush_result: int,
        no_duplicate: bool,
        valid_count: int,
    ) -> None:
        self.exception_status.sample(
            {
                "flush_result": flush_result,
                "cancel_effect": int(no_duplicate),
                "valid_count": valid_count,
            }
        )

    def reports(self) -> tuple[dict, ...]:
        return tuple(
            group.report()
            for group in (
                self.accept,
                self.eligibility,
                self.issue_group,
                self.exception_status,
            )
        )
