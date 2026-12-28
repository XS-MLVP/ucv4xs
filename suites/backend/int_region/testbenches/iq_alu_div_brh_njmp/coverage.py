"""Formal functional-coverage definitions for IssueQueueAluDivBrhNjmp.

The environment calls the ``sample_*`` helpers only at a real comparison or
accepted DUT event.  Merely declaring a bin or putting a scenario marker on a
test does not produce a hit.
"""

from toffee import Bin, CoverGroupDef, CoverPointDef

ADMISSION_DEF = CoverGroupDef(
    "admission",
    (
        CoverPointDef(
            "event",
            {
                "accepted_single": Bin.values("accepted_single"),
                "accepted_dual": Bin.values("accepted_dual"),
                "ready_low": Bin.values("ready_low"),
                "flush_blocked": Bin.values("flush_blocked"),
                "cap_full": Bin.values("cap_full"),
                "cap_release": Bin.values("cap_release"),
            },
            description=(
                "[CK-ENQ-ADMISSION, CK-ENQ-CAPACITY] "
                "在真实 enq/ready/flush 采样沿记录的接受、阻塞和容量事件"
            ),
        ),
    ),
    description="FG-ADMISSION",
)

SOURCE_CASE_DEF = CoverGroupDef(
    "source_case",
    (
        CoverPointDef(
            "source_case",
            {
                "immediate": Bin.values("immediate"),
                "busy_block": Bin.values("busy_block"),
                "wake_ready": Bin.values("wake_ready"),
            },
            description="[CK-SRC-READY] 由真实源状态和 wakeup 历史分类",
        ),
    ),
    description="FG-READY-ISSUE source readiness",
)

FU_PORT_DEF = CoverGroupDef(
    "fu_port",
    (
        CoverPointDef(
            "fu_port",
            {
                "alu_0": Bin.values("alu_0"),
                "div_0": Bin.values("div_0"),
                "brh_1": Bin.values("brh_1"),
                "njmp_1": Bin.values("njmp_1"),
            },
            description="[CK-FU-PORT] deqDelay_valid 上实际观测到的功能类型与通道",
        ),
    ),
    description="FG-READY-ISSUE routing",
)

ISSUE_CASE_DEF = CoverGroupDef(
    "issue_case",
    (
        CoverPointDef(
            "issue_case",
            {
                "no_dup": Bin.values("no_dup"),
                "retry": Bin.values("retry"),
                "final_retire": Bin.values("final_retire"),
                "dual_issue": Bin.values("dual_issue"),
                "multi_candidate": Bin.values("multi_candidate"),
            },
            description="[CK-ISSUE-ELIGIBILITY, CK-AGE-ORDER] 实际发射和响应历史分类",
        ),
    ),
    description="FG-READY-ISSUE eligibility",
)

OUTPUT_DEF = CoverGroupDef(
    "issue_output",
    (
        CoverPointDef(
            "event",
            {
                "payload_port0": Bin.values("payload_port0"),
                "payload_port1": Bin.values("payload_port1"),
                "wakeup_base": Bin.values("wakeup_base"),
                "wakeup_copy": Bin.values("wakeup_copy"),
                "counter_update": Bin.values("counter_update"),
            },
            description=(
                "[CK-DEQ-PAYLOAD, CK-WAKEUP, CK-COUNTER] "
                "真实发射载荷、wakeup 侧带与计数比较事件"
            ),
        ),
    ),
    description="FG-ISSUE-OUTPUT",
)

LIFECYCLE_DEF = CoverGroupDef(
    "lifecycle",
    (
        CoverPointDef(
            "event",
            {
                "response_fail": Bin.values("response_fail"),
                "response_success": Bin.values("response_success"),
                "cross_isolation": Bin.values("cross_isolation"),
                "flush_cancel": Bin.values("flush_cancel"),
                "flush_keep": Bin.values("flush_keep"),
                "cancel_match": Bin.values("cancel_match"),
                "cancel_mismatch": Bin.values("cancel_mismatch"),
                "reset_idle": Bin.values("reset_idle"),
                "reset_inflight": Bin.values("reset_inflight"),
            },
            description=(
                "[CK-RESPONSE-RETIRE, CK-FLUSH, CK-CANCEL, CK-RESET] "
                "真实响应、flush、cancel 与 reset 后的观察和比较事件"
            ),
        ),
    ),
    description="FG-LIFECYCLE",
)

FORMAL_DEFS = {
    "admission": ADMISSION_DEF,
    "source_case": SOURCE_CASE_DEF,
    "fu_port": FU_PORT_DEF,
    "issue_case": ISSUE_CASE_DEF,
    "issue_output": OUTPUT_DEF,
    "lifecycle": LIFECYCLE_DEF,
}


def instantiate_coverage():
    """Create the formal group instances registered by the environment."""
    return {name: definition.instantiate(f"issuequeue.{name}") for name, definition in FORMAL_DEFS.items()}


class CoverageRecorder:
    """Own the formal groups and expose only observed-event sampling methods."""

    def __init__(self):
        self.admission = ADMISSION_DEF.instantiate("issuequeue.admission")
        self.source_case = SOURCE_CASE_DEF.instantiate("issuequeue.source_case")
        self.fu_port = FU_PORT_DEF.instantiate("issuequeue.fu_port")
        self.issue_case = ISSUE_CASE_DEF.instantiate("issuequeue.issue_case")
        self.issue_output = OUTPUT_DEF.instantiate("issuequeue.issue_output")
        self.lifecycle = LIFECYCLE_DEF.instantiate("issuequeue.lifecycle")

    def execution_groups(self):
        return [
            self.admission,
            self.source_case,
            self.fu_port,
            self.issue_case,
            self.issue_output,
            self.lifecycle,
        ]

    def sample_admission(self, event):
        self.admission.sample({"event": event})

    def sample_source_case(self, value):
        self.source_case.sample({"source_case": value})

    def sample_fu_port(self, value):
        self.fu_port.sample({"fu_port": value})

    def sample_issue_case(self, value):
        self.issue_case.sample({"issue_case": value})

    def sample_issue_output(self, event):
        self.issue_output.sample({"event": event})

    def sample_lifecycle(self, event):
        self.lifecycle.sample({"event": event})


def sample_event(groups, group_name, point_name, value):
    """Compatibility helper for callers that already own group instances."""
    groups[group_name].sample({point_name: value})
