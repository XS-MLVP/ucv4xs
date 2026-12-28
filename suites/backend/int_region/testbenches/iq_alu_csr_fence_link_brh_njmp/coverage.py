"""Functional coverage model for IssueQueueAluCsrFenceLinkBrhNjmp.

Formal groups cover the ten active checkpoints in the verification specification.
CK-FLUSH-CANCEL remains a specification gap until its independent flush contract
is confirmed, so it intentionally has no formal bin requirement here.
"""

from toffee import Bin, CoverGroupDef, CoverPointDef


RESET_COVERAGE = CoverGroupDef(
    "issue_queue_reset",
    (
        CoverPointDef(
            "quiescent",
            {"idle": Bin.values(1)},
            description=(
                "[CK-RESET] 复位释放后无伪 deq/wakeup 且 ready 按容量规则恢复"
            ),
        ),
    ),
    description="[CK-RESET] 复位后的外部静默与 ready 恢复",
)

ENQUEUE_COVERAGE = CoverGroupDef(
    "issue_queue_enqueue",
    (
        CoverPointDef(
            "accepted_lane",
            {
                "none": Bin.values(0),
                "lane0": Bin.values(1),
                "lane1": Bin.values(2),
                "dual": Bin.values(3),
            },
            description="[CK-ENQ-HANDSHAKE] 实际接受的 enq 通道集合",
        ),
        CoverPointDef(
            "flush_blocked",
            {"blocked": Bin.values(1)},
            description="[CK-ENQ-HANDSHAKE] flush 同拍入队被阻断",
        ),
        CoverPointDef(
            "capacity_ready",
            {"deasserted": Bin.values(0), "recovered": Bin.values(1)},
            description="[CK-ENQ-CAPACITY] 容量边界 ready 撤销与恢复",
        ),
    ),
    description="[CK-ENQ-HANDSHAKE, CK-ENQ-CAPACITY] 入队握手、flush 阻断与容量背压",
)

ISSUE_COVERAGE = CoverGroupDef(
    "issue_queue_issue",
    (
        CoverPointDef(
            "eligible_port",
            {"port0": Bin.values(0), "port1": Bin.values(1)},
            description="[CK-DEQ-ELIGIBILITY] 实际发射端口",
        ),
        CoverPointDef(
            "mutex",
            {"no_duplicate": Bin.values(1)},
            description="[CK-DEQ-ELIGIBILITY] 同一合法条目同拍不双发",
        ),
        CoverPointDef(
            "payload_port",
            {"port0": Bin.values(0), "port1": Bin.values(1)},
            description="[CK-DEQ-PAYLOAD] 已比较 deq/og1 payload 的发射端口",
        ),
    ),
    description="[CK-DEQ-ELIGIBILITY, CK-DEQ-PAYLOAD] 端口资格、互斥与 payload 比较",
)

SOURCE_WAKEUP_COVERAGE = CoverGroupDef(
    "issue_queue_source_wakeup",
    (
        CoverPointDef(
            "wakeup_match",
            {"miss": Bin.values(0), "match": Bin.values(1)},
            description="[CK-WAKEUP-IN] 源唤醒匹配与不匹配对照",
        ),
    ),
    description="[CK-WAKEUP-IN] 源状态唤醒匹配结果",
)

EXU_WAKEUP_OUT_COVERAGE = CoverGroupDef(
    "issue_queue_exu_wakeup_out",
    (
        CoverPointDef(
            "exu_priority",
            {"suppressed": Bin.values(1)},
            description="[CK-EXU-PRIORITY] EXU0 有效时 deq0 被抑制",
        ),
        CoverPointDef(
            "wakeup_event",
            {"idle": Bin.values(0), "event": Bin.values(1)},
            description="[CK-WAKEUP-OUT] 无事件空闲与端口 0 wakeup 输出",
        ),
    ),
    description="[CK-EXU-PRIORITY, CK-WAKEUP-OUT] EXU 抢占与 wakeup 输出",
)

REPLAY_COVERAGE = CoverGroupDef(
    "issue_queue_replay",
    (
        CoverPointDef(
            "replay_outcome",
            {
                "failed_replayed": Bin.values(1),
                "final_released": Bin.values(2),
            },
            description="[CK-RESP-REPLAY] 失败重发与最终成功释放",
        ),
    ),
    description="[CK-RESP-REPLAY] 响应驱动的重发与释放结果域",
)

VALID_COUNT_COVERAGE = CoverGroupDef(
    "issue_queue_valid_count",
    (
        CoverPointDef(
            "count_match",
            {"match": Bin.values(1)},
            description="[CK-VALID-COUNT] valid count 与独立模型逐拍一致",
        ),
    ),
    description="[CK-VALID-COUNT] 两端口可发射余额比较",
)

FORMAL_COVERAGE_DEFS = (
    RESET_COVERAGE,
    ENQUEUE_COVERAGE,
    ISSUE_COVERAGE,
    SOURCE_WAKEUP_COVERAGE,
    EXU_WAKEUP_OUT_COVERAGE,
    REPLAY_COVERAGE,
    VALID_COUNT_COVERAGE,
)


def instantiate_coverage(run_id=None):
    """Create one formal coverage-group instance per defined group."""
    return tuple(
        group_def.instantiate(f"issue_queue.{group_def.name}", run_id=run_id)
        for group_def in FORMAL_COVERAGE_DEFS
    )


class QueueCoverageSampler:
    """Sample formal groups from the single transaction comparison path."""

    def __init__(self, run_id=None):
        self.reset = RESET_COVERAGE.instantiate(
            "issue_queue.issue_queue_reset", run_id=run_id
        )
        self.enqueue = ENQUEUE_COVERAGE.instantiate(
            "issue_queue.issue_queue_enqueue", run_id=run_id
        )
        self.issue = ISSUE_COVERAGE.instantiate(
            "issue_queue.issue_queue_issue", run_id=run_id
        )
        self.source_wakeup = SOURCE_WAKEUP_COVERAGE.instantiate(
            "issue_queue.issue_queue_source_wakeup", run_id=run_id
        )
        self.exu_wakeup_out = EXU_WAKEUP_OUT_COVERAGE.instantiate(
            "issue_queue.issue_queue_exu_wakeup_out", run_id=run_id
        )
        self.replay = REPLAY_COVERAGE.instantiate(
            "issue_queue.issue_queue_replay", run_id=run_id
        )
        self.valid_count = VALID_COUNT_COVERAGE.instantiate(
            "issue_queue.issue_queue_valid_count", run_id=run_id
        )

    def sample_reset(self, quiescent, *, metadata=None):
        return self.reset.sample(
            {"quiescent": int(bool(quiescent))}, metadata=metadata
        )

    def sample_enqueue(
        self,
        *,
        accepted_lane,
        flush_blocked,
        capacity_ready,
        metadata=None,
    ):
        return self.enqueue.sample(
            {
                "accepted_lane": int(accepted_lane),
                "flush_blocked": int(bool(flush_blocked)),
                "capacity_ready": int(bool(capacity_ready)),
            },
            metadata=metadata,
        )

    def sample_issue(
        self,
        *,
        eligible_port,
        mutex_ok,
        payload_port,
        metadata=None,
    ):
        return self.issue.sample(
            {
                "eligible_port": int(eligible_port),
                "mutex": int(bool(mutex_ok)),
                "payload_port": int(payload_port),
            },
            metadata=metadata,
        )

    def sample_source_wakeup(self, matched, *, metadata=None):
        return self.source_wakeup.sample(
            {"wakeup_match": int(bool(matched))}, metadata=metadata
        )

    def sample_exu_wakeup(
        self,
        *,
        exu_suppressed,
        wakeup_event,
        metadata=None,
    ):
        return self.exu_wakeup_out.sample(
            {
                "exu_priority": int(bool(exu_suppressed)),
                "wakeup_event": int(bool(wakeup_event)),
            },
            metadata=metadata,
        )

    def sample_replay(self, outcome, *, metadata=None):
        return self.replay.sample(
            {"replay_outcome": int(outcome)}, metadata=metadata
        )

    def sample_valid_count(self, matched, *, metadata=None):
        return self.valid_count.sample(
            {"count_match": int(bool(matched))}, metadata=metadata
        )

    def groups(self):
        return (
            self.reset,
            self.enqueue,
            self.issue,
            self.source_wakeup,
            self.exu_wakeup_out,
            self.replay,
            self.valid_count,
        )
