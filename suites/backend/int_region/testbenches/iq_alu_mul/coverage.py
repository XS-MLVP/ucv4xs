"""Formal functional coverage for IssueQueueAluMul.

Each point is sampled only after the environment has observed a real DUT
transaction and compared it at the corresponding checkpoint.
"""

from toffee import Bin, CoverGroupDef, CoverPointDef, CrossDef


ENQ_HANDSHAKE = CoverGroupDef(
    "issuequeue_alumul_enq_handshake",
    (
        CoverPointDef(
            "result",
            {
                "accepted": Bin.values(0),
                "rejected_flush": Bin.values(1),
                "rejected_not_ready": Bin.values(2),
            },
            description="[CK-ENQ-HANDSHAKE] 合法 ready/flush 条件下入队接受或拒绝",
        ),
    ),
    description="FG-ENQ: 入队握手和 flush 抑制",
)

ENQ_PAYLOAD = CoverGroupDef(
    "issuequeue_alumul_enq_payload",
    (
        CoverPointDef(
            "kind",
            {"alu": Bin.values(0), "mul": Bin.values(1)},
            description="[CK-ENQ-PAYLOAD] 已比较的 ALU/MUL 入队字段保持",
        ),
        CoverPointDef(
            "source_route",
            {"zero": Bin.values(0), "imm": Bin.values(1), "reg": Bin.values(2)},
            description="[CK-ENQ-PAYLOAD] 已比较的 zero/imm/reg 源来源",
        ),
    ),
    (
        CrossDef(
            "kind_x_source_route",
            ("kind", "source_route"),
            description="[CK-ENQ-PAYLOAD] ALU/MUL 与 zero/imm/reg 源来源组合",
        ),
    ),
    description="FG-ENQ: 接受字段与源类型保持",
)

ENQ_CAPACITY = CoverGroupDef(
    "issuequeue_alumul_enq_capacity",
    (
        CoverPointDef(
            "state",
            {"backpressure": Bin.values(0), "resumed": Bin.values(1)},
            description="[CK-ENQ-CAPACITY] 容量背压与释放后恢复",
        ),
    ),
    description="FG-ENQ: 队列容量和背压",
)

SRC_READY = CoverGroupDef(
    "issuequeue_alumul_src_ready",
    (
        CoverPointDef(
            "phase",
            {"waiting": Bin.values(0), "released": Bin.values(1)},
            description="[CK-SRC-READY] 源未就绪等待与合法解除等待",
        ),
    ),
    description="FG-ISSUE: 源就绪",
)

WAKEUP = CoverGroupDef(
    "issuequeue_alumul_wakeup",
    (
        CoverPointDef(
            "source",
            {"wb": Bin.values(0), "iq": Bin.values(1)},
            description="[CK-WAKEUP] 匹配 WB/IQ 唤醒来源",
        ),
        CoverPointDef(
            "result",
            {
                "matched": Bin.values(0),
                "rejected_mismatch": Bin.values(1),
                "rejected_cancel": Bin.values(2),
            },
            description="[CK-WAKEUP] 匹配、不匹配和取消唤醒结果",
        ),
    ),
    description="FG-ISSUE: 唤醒匹配与拒绝",
)

AGE_SELECT = CoverGroupDef(
    "issuequeue_alumul_age_select",
    (
        CoverPointDef(
            "choice",
            {
                "complex_oldest": Bin.values(0),
                "simple_oldest": Bin.values(1),
                "enq_oldest": Bin.values(2),
                "same_class_fifo": Bin.values(3),
            },
            description="[CK-AGE-SELECT] 复杂/简单/入队槽及同类最老选择",
        ),
    ),
    description="FG-ISSUE: 年龄和类别仲裁",
)

DEQ_LATENCY = CoverGroupDef(
    "issuequeue_alumul_deq_latency",
    (
        CoverPointDef(
            "phase",
            {
                "idle": Bin.values(0),
                "next_cycle_issue": Bin.values(1),
                "unready_suppressed": Bin.values(2),
            },
            description="[CK-DEQ-LATENCY] 空队列、下一拍发射和未就绪抑制",
        ),
    ),
    description="FG-ISSUE: 发射延迟",
)

DEQ_PAYLOAD = CoverGroupDef(
    "issuequeue_alumul_deq_payload",
    (
        CoverPointDef(
            "kind",
            {"alu": Bin.values(0), "mul": Bin.values(1)},
            description="[CK-DEQ-PAYLOAD] 已比较的 ALU/MUL 发射负载",
        ),
        CoverPointDef(
            "source_route",
            {"zero": Bin.values(0), "imm": Bin.values(1), "reg": Bin.values(2)},
            description="[CK-DEQ-PAYLOAD] 已比较的发射源来源",
        ),
    ),
    (
        CrossDef(
            "kind_x_source_route",
            ("kind", "source_route"),
            description="[CK-DEQ-PAYLOAD] 发射 ALU/MUL 与 zero/imm/reg 源来源组合",
        ),
    ),
    description="FG-ISSUE: 发射负载与伴随 payload",
)

BUSY_TABLE = CoverGroupDef(
    "issuequeue_alumul_busy_table",
    (
        CoverPointDef(
            "case",
            {
                "alu_issue": Bin.values(0),
                "mul_issue": Bin.values(1),
                "fail_clear": Bin.values(2),
                "success_no_stall": Bin.values(3),
            },
            description="[CK-BUSY-TABLE] ALU/MUL 忙表发射、失败清除和恢复",
        ),
    ),
    description="FG-RESPONSE: 功能单元忙表",
)

RESPONSE_LIFECYCLE = CoverGroupDef(
    "issuequeue_alumul_response_lifecycle",
    (
        CoverPointDef(
            "phase",
            {
                "hold": Bin.values(0),
                "fail_retry": Bin.values(1),
                "success_clear": Bin.values(2),
            },
            description="[CK-RESPONSE-LIFECYCLE] 响应保持、失败重试和成功释放",
        ),
    ),
    description="FG-RESPONSE: 条目响应生命周期",
)

FLUSH_CANCEL = CoverGroupDef(
    "issuequeue_alumul_flush_cancel",
    (
        CoverPointDef(
            "control",
            {
                "flush_remove": Bin.values(0),
                "flush_keep": Bin.values(1),
                "cancel_suppress": Bin.values(2),
                "cancel_ignore": Bin.values(3),
            },
            description="[CK-FLUSH-CANCEL] flush 移除/保留和 cancel 抑制/忽略",
        ),
    ),
    description="FG-CONTROL: 冲刷和取消",
)

RESET = CoverGroupDef(
    "issuequeue_alumul_reset",
    (
        CoverPointDef(
            "phase",
            {
                "reset_clear": Bin.values(0),
                "ready_resume": Bin.values(1),
                "new_issue": Bin.values(2),
            },
            description="[CK-RESET] 复位清空、ready 恢复和新事务发射",
        ),
    ),
    description="FG-CONTROL: 复位恢复",
)

FORMAL_GROUP_DEFS = {
    "enq_handshake": ENQ_HANDSHAKE,
    "enq_payload": ENQ_PAYLOAD,
    "enq_capacity": ENQ_CAPACITY,
    "src_ready": SRC_READY,
    "wakeup": WAKEUP,
    "age_select": AGE_SELECT,
    "deq_latency": DEQ_LATENCY,
    "deq_payload": DEQ_PAYLOAD,
    "busy_table": BUSY_TABLE,
    "response_lifecycle": RESPONSE_LIFECYCLE,
    "flush_cancel": FLUSH_CANCEL,
    "reset": RESET,
}


def instantiate_formal_groups(prefix: str = "issuequeuealumul") -> dict:
    """Instantiate one capture-enabled group per functional checkpoint."""
    return {
        name: definition.instantiate(f"{prefix}.{name}", capture=True)
        for name, definition in FORMAL_GROUP_DEFS.items()
    }


class FormalCoverage:
    """Own the capture-enabled formal groups and expose comparison-gated samplers."""

    def __init__(self, prefix: str = "issuequeuealumul"):
        self.enq_handshake = ENQ_HANDSHAKE.instantiate(
            f"{prefix}.enq_handshake", capture=True
        )
        self.enq_payload = ENQ_PAYLOAD.instantiate(
            f"{prefix}.enq_payload", capture=True
        )
        self.enq_capacity = ENQ_CAPACITY.instantiate(
            f"{prefix}.enq_capacity", capture=True
        )
        self.src_ready = SRC_READY.instantiate(f"{prefix}.src_ready", capture=True)
        self.wakeup = WAKEUP.instantiate(f"{prefix}.wakeup", capture=True)
        self.age_select = AGE_SELECT.instantiate(
            f"{prefix}.age_select", capture=True
        )
        self.deq_latency = DEQ_LATENCY.instantiate(
            f"{prefix}.deq_latency", capture=True
        )
        self.deq_payload = DEQ_PAYLOAD.instantiate(
            f"{prefix}.deq_payload", capture=True
        )
        self.busy_table = BUSY_TABLE.instantiate(
            f"{prefix}.busy_table", capture=True
        )
        self.response_lifecycle = RESPONSE_LIFECYCLE.instantiate(
            f"{prefix}.response_lifecycle", capture=True
        )
        self.flush_cancel = FLUSH_CANCEL.instantiate(
            f"{prefix}.flush_cancel", capture=True
        )
        self.reset = RESET.instantiate(f"{prefix}.reset", capture=True)

    def sample_enq_handshake(self, values: dict, metadata: dict | None = None):
        return self.enq_handshake.sample(values, metadata=metadata, details=False)

    def sample_enq_payload(self, values: dict, metadata: dict | None = None):
        return self.enq_payload.sample(values, metadata=metadata, details=False)

    def sample_enq_capacity(self, values: dict, metadata: dict | None = None):
        return self.enq_capacity.sample(values, metadata=metadata, details=False)

    def sample_src_ready(self, values: dict, metadata: dict | None = None):
        return self.src_ready.sample(values, metadata=metadata, details=False)

    def sample_wakeup(self, values: dict, metadata: dict | None = None):
        return self.wakeup.sample(values, metadata=metadata, details=False)

    def sample_age_select(self, values: dict, metadata: dict | None = None):
        return self.age_select.sample(values, metadata=metadata, details=False)

    def sample_deq_latency(self, values: dict, metadata: dict | None = None):
        return self.deq_latency.sample(values, metadata=metadata, details=False)

    def sample_deq_payload(self, values: dict, metadata: dict | None = None):
        return self.deq_payload.sample(values, metadata=metadata, details=False)

    def sample_busy_table(self, values: dict, metadata: dict | None = None):
        return self.busy_table.sample(values, metadata=metadata, details=False)

    def sample_response_lifecycle(self, values: dict, metadata: dict | None = None):
        return self.response_lifecycle.sample(
            values, metadata=metadata, details=False
        )

    def sample_flush_cancel(self, values: dict, metadata: dict | None = None):
        return self.flush_cancel.sample(values, metadata=metadata, details=False)

    def sample_reset(self, values: dict, metadata: dict | None = None):
        return self.reset.sample(values, metadata=metadata, details=False)


def checkpoint_to_group() -> dict[str, str]:
    """Return the explicit checkpoint-to-group association used by tests."""
    return {
        "CK-ENQ-HANDSHAKE": "enq_handshake",
        "CK-ENQ-PAYLOAD": "enq_payload",
        "CK-ENQ-CAPACITY": "enq_capacity",
        "CK-SRC-READY": "src_ready",
        "CK-WAKEUP": "wakeup",
        "CK-AGE-SELECT": "age_select",
        "CK-DEQ-LATENCY": "deq_latency",
        "CK-DEQ-PAYLOAD": "deq_payload",
        "CK-BUSY-TABLE": "busy_table",
        "CK-RESPONSE-LIFECYCLE": "response_lifecycle",
        "CK-FLUSH-CANCEL": "flush_cancel",
        "CK-RESET": "reset",
    }
