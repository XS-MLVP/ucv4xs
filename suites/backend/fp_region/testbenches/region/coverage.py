"""Functional coverage model for FltRegionModule.

Each point description begins with the associated CK id(s) from
docs/spec/design/FltRegionModule.md. Bins are defined over values observed on
real transactions/comparisons by env/checker; scenario markers alone do not
sample these points. All formal groups use default capture=True.
"""

from toffee import Bin, CoverGroupDef, CoverPointDef, Execution, RisingEdge

FLOW = CoverGroupDef(
    "flow",
    (
        CoverPointDef(
            "reset_window",
            {"idle_ok": Bin.values(0), "inflight_ok": Bin.values(1)},
            description="[CK-RESET] 复位窗口后所有写回/唤醒空闲且 canAccept 恢复",
        ),
        CoverPointDef(
            "enq_accept",
            {"accepted": Bin.values(1), "full_blocked": Bin.values(0)},
            description="[CK-ENQ-ACCEPT] 队列 canAccept=1 接受 uop / canAccept=0 满阻塞",
        ),
        CoverPointDef(
            "issue_order",
            {"dep_wait": Bin.values(0), "age_first": Bin.values(1)},
            description="[CK-ISSUE-READY] 依赖未就绪不发射 / 就绪按年龄发射",
        ),
        CoverPointDef(
            "flush_action",
            {"cancel": Bin.values(0), "keep": Bin.values(1)},
            description="[CK-FLUSH] 匹配 flush 取消 / 未匹配保留",
        ),
        CoverPointDef(
            "loadcancel",
            {"cancel_observed": Bin.values(1)},
            description="[CK-LOADCANCEL] 观察到 load cancel 对依赖 uop 的取消",
        ),
    ),
    goal=80.0,
    description="FG-FLOW 复位/入队/发射/flush/load cancel 实测覆盖",
)

EXEC = CoverGroupDef(
    "exec",
    (
        CoverPointDef(
            "falu_op",
            {
                "fadd": Bin.values(0),
                "fsub": Bin.values(1),
                "fmin": Bin.values(2),
                "fmax": Bin.values(3),
                "fsgnj": Bin.values(5),
                "fsgnjn": Bin.values(6),
                "fsgnjx": Bin.values(7),
                "fma": Bin.values(10),
            },
            description="[CK-FALU] FALU opcode 类别实测结果比较",
        ),
        CoverPointDef(
            "fmul_op",
            {"fmul": Bin.values(0), "fma": Bin.values(1)},
            description="[CK-FMUL] FMUL/FMA 类别实测结果比较",
        ),
        CoverPointDef(
            "fdiv_op",
            {"fdiv": Bin.values(0), "fsqrt": Bin.values(1)},
            description="[CK-FDIV] FDIV/FSQRT 类别实测结果比较",
        ),
        CoverPointDef(
            "fcvt_kind",
            {
                "int2fp": Bin.values(0),
                "fp2int": Bin.values(1),
                "fp2fp": Bin.values(2),
                "fmv": Bin.values(3),
            },
            description="[CK-FCVT] 转换类别实测结果比较",
        ),
        CoverPointDef(
            "fcmp_kind",
            {
                "feq": Bin.values(0),
                "flt": Bin.values(1),
                "fle": Bin.values(2),
                "fltq": Bin.values(3),
                "fleq": Bin.values(4),
                "fclass": Bin.values(5),
            },
            description="[CK-FCMP] 比较类别实测结果比较",
        ),
        CoverPointDef(
            "fp_fmt",
            {"f16": Bin.values(1), "f32": Bin.values(2), "f64": Bin.values(3)},
            description="[CK-FALU, CK-FMUL, CK-FDIV, CK-FCVT, CK-FCMP] 浮点格式覆盖",
        ),
        CoverPointDef(
            "frm_used",
            {
                "rne": Bin.values(0),
                "rtz": Bin.values(1),
                "rdn": Bin.values(2),
                "rup": Bin.values(3),
                "rmm": Bin.values(4),
                "dynamic": Bin.values(7),
            },
            description="[CK-FRM] 舍入模式/动态 frm 实测",
        ),
    ),
    goal=80.0,
    description="FG-EXEC 浮点执行结果与格式/舍入覆盖",
)

RF = CoverGroupDef(
    "rf",
    (
        CoverPointDef(
            "rf_access",
            {"write_read": Bin.values(0), "same_addr": Bin.values(1)},
            description="[CK-RF-ACCESS] 写后读与同拍同址读写实测",
        ),
        CoverPointDef(
            "arb_load",
            {"single": Bin.values(0), "concurrent": Bin.values(1)},
            description="[CK-RF-ARB] 单路/多路并发读请求实测",
        ),
        CoverPointDef(
            "bypass_path",
            {"forwarded": Bin.values(0), "rf_read": Bin.values(1)},
            description="[CK-BYPASS] 旁路命中与寄存器堆读出路径实测",
        ),
    ),
    goal=80.0,
    description="FG-RF 寄存器堆/仲裁/旁路覆盖",
)

WB = CoverGroupDef(
    "wb",
    (
        CoverPointDef(
            "wb_channel",
            {
                "fp_wb": Bin.values(0),
                "rob": Bin.values(1),
                "wakeup": Bin.values(2),
                "topdown": Bin.values(3),
            },
            description="[CK-WB-BROADCAST] 写回/ROB/唤醒/topdown 通道实测",
        ),
        CoverPointDef(
            "busy_state",
            {"empty": Bin.values(0), "occupied": Bin.values(1)},
            description="[CK-BUSYTABLE] busy table 空/占用状态实测",
        ),
        CoverPointDef(
            "int2fp_kind",
            {
                "fpwbnext": Bin.values(0),
                "m3wakeup": Bin.values(1),
                "m4wakeup": Bin.values(2),
                "wakeup_i2f": Bin.values(3),
            },
            description="[CK-INT2FP] int 域写回/唤醒转发实测",
        ),
        CoverPointDef(
            "vec_kind",
            {"read": Bin.values(0), "writeback": Bin.values(1)},
            description="[CK-VEC] vec 域读回与写回广播实测",
        ),
    ),
    goal=80.0,
    description="FG-WB 写回广播/跨域/busy 覆盖",
)

GROUP_DEFS = {
    "flow": FLOW,
    "exec": EXEC,
    "rf": RF,
    "wb": WB,
}


def build_coverage():
    """Instantiate all formal functional coverage groups (capture=True)."""
    return {name: definition.instantiate(f"fltregionmodule.{name}") for name, definition in GROUP_DEFS.items()}


class CoverageSampler:
    """Manual sampling path fed by the env/checker's real transaction snapshots.

    Every payload is built only from values decoded from a real DUT response or
    from the executed comparison event; no scenario name alone is sampled.
    """

    def __init__(self, groups=None):
        self.groups = groups if groups is not None else build_coverage()

    def sample_flow(self, *, reset_window=None, enq_accept=None, issue_order=None,
                    flush_action=None, loadcancel=None):
        payload = {
            "reset_window": -1 if reset_window is None else reset_window,
            "enq_accept": -1 if enq_accept is None else enq_accept,
            "issue_order": -1 if issue_order is None else issue_order,
            "flush_action": -1 if flush_action is None else flush_action,
            "loadcancel": -1 if loadcancel is None else loadcancel,
        }
        self.groups["flow"].sample(payload)

    def sample_exec(self, *, falu_op=None, fmul_op=None, fdiv_op=None, fcvt_kind=None,
                    fcmp_kind=None, fp_fmt=None, frm_used=None):
        payload = {
            "falu_op": -1 if falu_op is None else falu_op,
            "fmul_op": -1 if fmul_op is None else fmul_op,
            "fdiv_op": -1 if fdiv_op is None else fdiv_op,
            "fcvt_kind": -1 if fcvt_kind is None else fcvt_kind,
            "fcmp_kind": -1 if fcmp_kind is None else fcmp_kind,
            "fp_fmt": -1 if fp_fmt is None else fp_fmt,
            "frm_used": -1 if frm_used is None else frm_used,
        }
        self.groups["exec"].sample(payload)

    def sample_rf(self, *, rf_access=None, arb_load=None, bypass_path=None):
        payload = {
            "rf_access": -1 if rf_access is None else rf_access,
            "arb_load": -1 if arb_load is None else arb_load,
            "bypass_path": -1 if bypass_path is None else bypass_path,
        }
        self.groups["rf"].sample(payload)

    def sample_wb(self, *, wb_channel=None, busy_state=None, int2fp_kind=None, vec_kind=None):
        payload = {
            "wb_channel": -1 if wb_channel is None else wb_channel,
            "busy_state": -1 if busy_state is None else busy_state,
            "int2fp_kind": -1 if int2fp_kind is None else int2fp_kind,
            "vec_kind": -1 if vec_kind is None else vec_kind,
        }
        self.groups["wb"].sample(payload)


def attach_coverage_to_execution(backend, clock, fields_by_group, groups=None):
    """Bind every formal group to a clock trigger and register it on Execution.

    `fields_by_group[name]` maps each point name in the group to the real
    signal/field expression that supplies its sampled value. Callers must pass
    fields that only observe transaction/comparison-qualified values.
    """
    groups = build_coverage() if groups is None else groups
    for name, group in groups.items():
        group.bind(trigger=RisingEdge(clock), fields=fields_by_group[name], strategy="auto")
    return Execution(backend, coverage=[group for group in groups.values()])


def build_flow_execution(backend, clock, reset_window, enq_accept, issue_order, flush_action, loadcancel):
    group = FLOW.instantiate("fltregionmodule.flow")
    group.bind(
        trigger=RisingEdge(clock),
        fields={
            "reset_window": reset_window,
            "enq_accept": enq_accept,
            "issue_order": issue_order,
            "flush_action": flush_action,
            "loadcancel": loadcancel,
        },
        strategy="auto",
    )
    return Execution(backend, coverage=[group])


def build_exec_execution(backend, clock, falu_op, fmul_op, fdiv_op, fcvt_kind, fcmp_kind, fp_fmt, frm_used):
    group = EXEC.instantiate("fltregionmodule.exec")
    group.bind(
        trigger=RisingEdge(clock),
        fields={
            "falu_op": falu_op,
            "fmul_op": fmul_op,
            "fdiv_op": fdiv_op,
            "fcvt_kind": fcvt_kind,
            "fcmp_kind": fcmp_kind,
            "fp_fmt": fp_fmt,
            "frm_used": frm_used,
        },
        strategy="auto",
    )
    return Execution(backend, coverage=[group])


def build_rf_execution(backend, clock, rf_access, arb_load, bypass_path):
    group = RF.instantiate("fltregionmodule.rf")
    group.bind(
        trigger=RisingEdge(clock),
        fields={"rf_access": rf_access, "arb_load": arb_load, "bypass_path": bypass_path},
        strategy="auto",
    )
    return Execution(backend, coverage=[group])


def build_wb_execution(backend, clock, wb_channel, busy_state, int2fp_kind, vec_kind):
    group = WB.instantiate("fltregionmodule.wb")
    group.bind(
        trigger=RisingEdge(clock),
        fields={
            "wb_channel": wb_channel,
            "busy_state": busy_state,
            "int2fp_kind": int2fp_kind,
            "vec_kind": vec_kind,
        },
        strategy="auto",
    )
    return Execution(backend, coverage=[group])


def sample_group(group, payload):
    """Sample a formal coverage group from a real transaction/comparison event."""
    return group.sample(payload)
