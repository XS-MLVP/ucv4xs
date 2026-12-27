"""Declarative functional coverage for IssueQueueAluBkuVset.

Formal groups correspond to planned verification checkpoints. Samples are
submitted only after the relevant transaction event has been observed and
compared; a hit records reached stimulus/observation, not correctness.
"""

from toffee import Bin, CoverGroupDef, CoverPointDef


ENQUEUE = CoverGroupDef(
    "enqueue",
    (
        CoverPointDef(
            "kind",
            {
                "enq0": Bin.values("enq0"),
                "enq1": Bin.values("enq1"),
                "dual": Bin.values("dual"),
            },
            description="[CK-ENQ-SINGLE] 实际接受的单路与双路入队事务类型",
        ),
    ),
).instantiate("IssueQueueAluBkuVset.enqueue")


ENQUEUE_FLUSH = CoverGroupDef(
    "enqueue_flush",
    (
        CoverPointDef(
            "result",
            {
                "accepted": Bin.values("accepted"),
                "blocked": Bin.values("blocked"),
            },
            description="[CK-ENQ-FLUSH] flush 同拍 valid 的接受与阻断结果",
        ),
    ),
).instantiate("IssueQueueAluBkuVset.enqueue_flush")


ISSUE_AGE = CoverGroupDef(
    "issue_age",
    (
        CoverPointDef(
            "age_relation",
            {
                "enq0_older": Bin.values("enq0_older"),
                "enq1_older": Bin.values("enq1_older"),
                "dual_same_cycle": Bin.values("dual_same_cycle"),
            },
            description="[CK-ISSUE-AGE] 已接受事务身份与首个出队身份之间可观察的年龄关系",
        ),
    ),
).instantiate("IssueQueueAluBkuVset.issue_age")


ISSUE_COMPLETE = CoverGroupDef(
    "issue_complete",
    (
        CoverPointDef(
            "completion_shape",
            {
                "single": Bin.values("single"),
                "multiple": Bin.values("multiple"),
                "settled_empty": Bin.values("settled_empty"),
            },
            description="[CK-ISSUE-COMPLETE] 出队完成与后续静默窗口的实际观察",
        ),
    ),
).instantiate("IssueQueueAluBkuVset.issue_complete")


SOURCE_GATE = CoverGroupDef(
    "source_gate",
    (
        CoverPointDef(
            "state",
            {
                "busy_blocked": Bin.values("busy_blocked"),
                "wake_completed": Bin.values("wake_completed"),
            },
            description="[CK-SOURCE-GATE] 源未就绪阻断与合法唤醒后完成的真实观察",
        ),
    ),
).instantiate("IssueQueueAluBkuVset.source_gate")


WAKEUP_ROUTE = CoverGroupDef(
    "wakeup_route",
    (
        CoverPointDef(
            "route",
            {
                "rfWen0": Bin.values("rfWen0"),
                "rfWen1_alu_vset": Bin.values("rfWen1_alu_vset"),
                "rfWen1_bku": Bin.values("rfWen1_bku"),
            },
            description="[CK-WAKEUP-ROUTE] 实际选择 uop 的写使能和 FU 类别与对外唤醒拍距",
        ),
    ),
).instantiate("IssueQueueAluBkuVset.wakeup_route")


PAYLOAD = CoverGroupDef(
    "payload",
    (
        CoverPointDef(
            "bundle",
            {
                "deq_fields": Bin.values("deq_fields"),
                "og1_fields": Bin.values("og1_fields"),
            },
            description="[CK-PAYLOAD-FIELDS] 同一被选 uop 在 deqDelay 与 OG1 payload 的实际字段比较",
        ),
    ),
).instantiate("IssueQueueAluBkuVset.payload")


VSET_FIELDS = CoverGroupDef(
    "vset_fields",
    (
        CoverPointDef(
            "form",
            {
                "ordinary": Bin.values("ordinary"),
                "x0x2_keep": Bin.values("x0x2_keep"),
            },
            description="[CK-VSET-FIELDS] 普通合法 VSET 与定向 x0,x0,x2 形态的实际字段比较",
        ),
    ),
).instantiate("IssueQueueAluBkuVset.vset_fields")


BUSY_GATE = CoverGroupDef(
    "busy_gate",
    (
        CoverPointDef(
            "state",
            {
                "blocked": Bin.values("blocked"),
                "allowed": Bin.values("allowed"),
            },
            description="[CK-BUSY-GATE] 忙表置位阻断与未阻断完成的实际出队观察",
        ),
    ),
).instantiate("IssueQueueAluBkuVset.busy_gate")


BUSY_RESPONSE = CoverGroupDef(
    "busy_response",
    (
        CoverPointDef(
            "response",
            {
                "deq_write": Bin.values("deq_write"),
                "og_response": Bin.values("og_response"),
            },
            description="[CK-BUSY-RESPONSE] 合法出队与 OG 响应后的忙表写输出观察",
        ),
    ),
).instantiate("IssueQueueAluBkuVset.busy_response")


FLUSH_BLOCK = CoverGroupDef(
    "flush_block",
    (
        CoverPointDef(
            "result",
            {
                "matched_removed": Bin.values("matched_removed"),
                "unmatched_preserved": Bin.values("unmatched_preserved"),
            },
            description="[CK-FLUSH-BLOCK] 匹配 flush 消失与未匹配事务保留的实际轨迹",
        ),
    ),
).instantiate("IssueQueueAluBkuVset.flush_block")


CANCEL = CoverGroupDef(
    "cancel",
    (
        CoverPointDef(
            "kind",
            {
                "og0": Bin.values("og0"),
                "load": Bin.values("load"),
                "control": Bin.values("control"),
            },
            description="[CK-CANCEL-BOUNDARY] OG0 cancel、load dependency cancel 与无取消对照",
        ),
    ),
).instantiate("IssueQueueAluBkuVset.cancel")


RESET_CLEAR = CoverGroupDef(
    "reset_clear",
    (
        CoverPointDef(
            "observation",
            {
                "clear_quiet": Bin.values("clear_quiet"),
                "old_not_revived": Bin.values("old_not_revived"),
            },
            description="[CK-RESET-CLEAR] 复位窗口无残留有效输出且旧事务不复活",
        ),
    ),
).instantiate("IssueQueueAluBkuVset.reset_clear")


RESET_RECOVER = CoverGroupDef(
    "reset_recover",
    (
        CoverPointDef(
            "result",
            {
                "new_completed": Bin.values("new_completed"),
            },
            description="[CK-RESET-RECOVER] 复位释放后新事务可接受并完成一次",
        ),
    ),
).instantiate("IssueQueueAluBkuVset.reset_recover")


FORMAL_GROUPS = (
    ENQUEUE,
    ENQUEUE_FLUSH,
    ISSUE_AGE,
    ISSUE_COMPLETE,
    SOURCE_GATE,
    WAKEUP_ROUTE,
    PAYLOAD,
    VSET_FIELDS,
    BUSY_GATE,
    BUSY_RESPONSE,
    FLUSH_BLOCK,
    CANCEL,
    RESET_CLEAR,
    RESET_RECOVER,
)


def sample_enqueue(kind: str) -> None:
    """Sample an accepted enq0/enq1/dual transaction after observation."""

    ENQUEUE.sample({"kind": kind})


def sample_enqueue_flush(result: str) -> None:
    """Sample the observed flush/enqueue collision result."""

    ENQUEUE_FLUSH.sample({"result": result})


def sample_issue_age(relation: str) -> None:
    """Sample an observed identity/age ordering relation."""

    ISSUE_AGE.sample({"age_relation": relation})


def sample_issue_complete(shape: str) -> None:
    """Sample an observed completion or settled-empty window."""

    ISSUE_COMPLETE.sample({"completion_shape": shape})


def sample_source_gate(state: str) -> None:
    """Sample a compared source-gating result."""

    SOURCE_GATE.sample({"state": state})


def sample_wakeup_route(route: str) -> None:
    """Sample a compared output wakeup route/timing event."""

    WAKEUP_ROUTE.sample({"route": route})


def sample_payload(bundle: str) -> None:
    """Sample a compared deqDelay or OG1 payload bundle."""

    PAYLOAD.sample({"bundle": bundle})


def sample_vset(form: str) -> None:
    """Sample a compared ordinary or x0,x0,x2 VSET field bundle."""

    VSET_FIELDS.sample({"form": form})


def sample_busy_gate(state: str) -> None:
    """Sample a checked busy-table gate result."""

    BUSY_GATE.sample({"state": state})


def sample_busy_response(response: str) -> None:
    """Sample a checked busy-table response/write observation."""

    BUSY_RESPONSE.sample({"response": response})


def sample_flush_block(result: str) -> None:
    """Sample a checked matched/unmatched flush outcome."""

    FLUSH_BLOCK.sample({"result": result})


def sample_cancel(kind: str) -> None:
    """Sample a checked cancel kind or no-cancel control."""

    CANCEL.sample({"kind": kind})


def sample_reset_clear(observation: str) -> None:
    """Sample a checked reset quiet/no-revival result."""

    RESET_CLEAR.sample({"observation": observation})


def sample_reset_recover(result: str) -> None:
    """Sample a checked post-reset recovery completion."""

    RESET_RECOVER.sample({"result": result})
