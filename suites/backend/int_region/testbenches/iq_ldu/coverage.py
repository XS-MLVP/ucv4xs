"""Functional coverage definitions for the IssueQueueLdu verification plan.

Each formal group has one source point so a sampled event never requires
inventing values for unrelated checkpoints.  Groups are sampled only after the
corresponding real DUT snapshot has been compared.
"""

from typing import Any

from toffee import Bin, CoverGroupDef, CoverPointDef

INGRESS_ENQ = CoverGroupDef(
    "IssueQueueLdu.ingress.enq",
    (
        CoverPointDef(
            "enq_outcome",
            {
                "single": Bin.values("single"),
                "dual": Bin.values("dual"),
            },
            description="[CK-ENQ] 实际握手并完成比较的单口或双口入队",
        ),
    ),
    goal=100.0,
    description="FG-INGRESS：合法 LDU uop 入队形态",
)

INGRESS_CAPACITY = CoverGroupDef(
    "IssueQueueLdu.ingress.capacity",
    (
        CoverPointDef(
            "capacity_state",
            {
                "full": Bin.values("full"),
                "recovered": Bin.values("recovered"),
            },
            description="[CK-ENQ-CAPACITY] 实际观察到满队列与释放后恢复",
        ),
    ),
    goal=100.0,
    description="FG-INGRESS：容量边界与恢复",
)

ISSUE_KIND = CoverGroupDef(
    "IssueQueueLdu.issue.kind",
    (
        CoverPointDef(
            "issue_kind",
            {
                "eligible": Bin.values("eligible"),
                "oldest": Bin.values("oldest"),
            },
            description="[CK-DEQ] 实际观察到可发射与 oldest 选择",
        ),
    ),
    goal=100.0,
    description="FG-ISSUE：发射选择",
)

ISSUE_PAYLOAD = CoverGroupDef(
    "IssueQueueLdu.issue.payload",
    (
        CoverPointDef(
            "payload_check",
            {
                "fields": Bin.values("fields"),
                "identity": Bin.values("identity"),
            },
            description="[CK-PAYLOAD] 实际完成发射 payload 字段与身份比较",
        ),
    ),
    goal=100.0,
    description="FG-ISSUE：发射结果字段保持",
)

WAKEUP_SOURCE = CoverGroupDef(
    "IssueQueueLdu.wakeup.source",
    (
        CoverPointDef(
            "source_event",
            {
                "match": Bin.values("match"),
                "nomatch": Bin.values("nomatch"),
            },
            description="[CK-SOURCE-READY] 实际观察到匹配与不匹配源 wakeup",
        ),
    ),
    goal=100.0,
    description="FG-WAKEUP：源就绪",
)

WAKEUP_OUT = CoverGroupDef(
    "IssueQueueLdu.wakeup.output",
    (
        CoverPointDef(
            "wakeup_out",
            {
                "valid": Bin.values("valid"),
                "invalid": Bin.values("invalid"),
            },
            description="[CK-WAKEUP-OUT] 实际比较有效与无效 load wakeup 输出",
        ),
    ),
    goal=100.0,
    description="FG-WAKEUP：输出 wakeup",
)

WAKEUP_BUSY = CoverGroupDef(
    "IssueQueueLdu.wakeup.busy",
    (
        CoverPointDef(
            "busy_event",
            {
                "block": Bin.values("block"),
                "recover": Bin.values("recover"),
            },
            description="[CK-BUSY-RESPONSE] 实际观察到 busy 阻塞与恢复窗口",
        ),
    ),
    goal=100.0,
    description="FG-WAKEUP：响应门控",
)

COUNT_EVENT = CoverGroupDef(
    "IssueQueueLdu.count.event",
    (
        CoverPointDef(
            "count_event",
            {
                "increment": Bin.values("increment"),
                "decrement": Bin.values("decrement"),
            },
            description="[CK-COUNT] 实际观察到计数增加与减少比较",
        ),
    ),
    goal=100.0,
    description="FG-ISSUE：validCntDeqVec_0 派生计数",
)

RESET_EVENT = CoverGroupDef(
    "IssueQueueLdu.reset.event",
    (
        CoverPointDef(
            "reset_event",
            {
                "clear": Bin.values("clear"),
                "new_txn": Bin.values("new_txn"),
            },
            description="[CK-RESET] 实际观察到复位清理与新事务结清",
        ),
    ),
    goal=100.0,
    description="FG-REDIRECT：复位清理与复位后接收",
)

DIAGNOSTIC = CoverGroupDef(
    "IssueQueueLdu.redirect_diagnostic",
    (
        CoverPointDef(
            "pending_contract",
            {
                "flush": Bin.values("flush"),
                "cancel": Bin.values("cancel"),
            },
            description="[CK-FLUSH, CK-CANCEL] 待独立合同确认的 redirect 诊断记录",
            weight=1,
        ),
    ),
    goal=0.0,
    description="未决 redirect 合同诊断组，不计正式验收",
)

FORMAL_GROUPS = (
    INGRESS_ENQ,
    INGRESS_CAPACITY,
    ISSUE_KIND,
    ISSUE_PAYLOAD,
    WAKEUP_SOURCE,
    WAKEUP_OUT,
    WAKEUP_BUSY,
    COUNT_EVENT,
    RESET_EVENT,
)
DIAGNOSTIC_GROUPS = (DIAGNOSTIC,)

_EVENT_BINDINGS = {
    "M-ENQ-SINGLE": ("ingress_enq", "enq_outcome", "single"),
    "M-ENQ-DUAL": ("ingress_enq", "enq_outcome", "dual"),
    "M-CAPACITY-FULL": ("ingress_capacity", "capacity_state", "full"),
    "M-CAPACITY-RECOVER": ("ingress_capacity", "capacity_state", "recovered"),
    "M-DEQ-READY-ONLY": ("issue_kind", "issue_kind", "eligible"),
    "M-DEQ-OLDEST": ("issue_kind", "issue_kind", "oldest"),
    "M-PAYLOAD-FIELDS": ("issue_payload", "payload_check", "fields"),
    "M-PAYLOAD-IDENTITY": ("issue_payload", "payload_check", "identity"),
    "M-SOURCE-MATCH": ("wakeup_source", "source_event", "match"),
    "M-SOURCE-NOMATCH": ("wakeup_source", "source_event", "nomatch"),
    "M-WAKEUP-VALID": ("wakeup_out", "wakeup_out", "valid"),
    "M-WAKEUP-INVALID": ("wakeup_out", "wakeup_out", "invalid"),
    "M-BUSY-BLOCK": ("wakeup_busy", "busy_event", "block"),
    "M-BUSY-RECOVER": ("wakeup_busy", "busy_event", "recover"),
    "M-COUNT-INCREMENT": ("count_event", "count_event", "increment"),
    "M-COUNT-DECREMENT": ("count_event", "count_event", "decrement"),
    "M-RESET-CLEAR": ("reset_event", "reset_event", "clear"),
    "M-RESET-NEW-TXN": ("reset_event", "reset_event", "new_txn"),
}


class FunctionalCoverage:
    """Sampling interface keyed by verification matrix IDs."""

    def __init__(self, instance_prefix: str = "IssueQueueLdu") -> None:
        self.groups = {
            "ingress_enq": INGRESS_ENQ.instantiate(f"{instance_prefix}.ingress.enq"),
            "ingress_capacity": INGRESS_CAPACITY.instantiate(
                f"{instance_prefix}.ingress.capacity"
            ),
            "issue_kind": ISSUE_KIND.instantiate(f"{instance_prefix}.issue.kind"),
            "issue_payload": ISSUE_PAYLOAD.instantiate(
                f"{instance_prefix}.issue.payload"
            ),
            "wakeup_source": WAKEUP_SOURCE.instantiate(
                f"{instance_prefix}.wakeup.source"
            ),
            "wakeup_out": WAKEUP_OUT.instantiate(f"{instance_prefix}.wakeup.output"),
            "wakeup_busy": WAKEUP_BUSY.instantiate(
                f"{instance_prefix}.wakeup.busy"
            ),
            "count_event": COUNT_EVENT.instantiate(f"{instance_prefix}.count.event"),
            "reset_event": RESET_EVENT.instantiate(f"{instance_prefix}.reset.event"),
        }
        self.diagnostic = DIAGNOSTIC.instantiate(
            f"{instance_prefix}.redirect_diagnostic", capture=False
        )

    def sample(self, matrix_id: str, **metadata: Any):
        """Sample one checked matrix outcome with optional cycle/UID metadata."""
        try:
            group_key, point, value = _EVENT_BINDINGS[matrix_id]
        except KeyError as exc:
            raise KeyError(f"unknown coverage matrix id: {matrix_id}") from exc
        return self.groups[group_key].sample(
            {point: value},
            metadata=metadata or None,
            details=False,
        )

    def sample_diagnostic(self, outcome: str, **metadata: Any):
        """Record a non-credit diagnostic sample for an unresolved redirect path."""
        if outcome not in {"flush", "cancel"}:
            raise ValueError(f"unsupported redirect diagnostic: {outcome}")
        return self.diagnostic.sample(
            {"pending_contract": outcome},
            metadata=metadata or None,
            details=False,
        )

    def report(self) -> dict[str, Any]:
        result = {name: group.report() for name, group in self.groups.items()}
        result["redirect_diagnostic"] = self.diagnostic.report()
        return result


DEFAULT_COVERAGE = FunctionalCoverage()
