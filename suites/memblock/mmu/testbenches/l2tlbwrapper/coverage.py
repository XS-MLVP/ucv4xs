"""Functional coverage model for the L2TLBWrapper DUT.

The four formal coverage groups are named after the coverage goals in
``ut_project/docs/spec/design/L2TLBWrapper.md`` (COV-FLOW, COV-LIMIT,
COV-DRAIN, COV-TAP).  Each coverpoint/cross description starts with the
checkpoint IDs from ``ut_project/docs/spec/verification/L2TLBWrapper.md`` that
it traces to, and explains which real DUT signal or transaction attribute is
observed.

All groups use one sampling method: manual transaction sampling from the
monitor/checker path.  The environment owns the independent ledger, observes a
real DUT snapshot, and calls the matching ``sample_*`` entry point once per
event in the same consumption path that performs the independent comparison.
No group is bound to an ``Execution`` here because these are transaction-level
samples; binding and actual hits are verified in the environment/run stages.
"""

from toffee import Bin, CoverGroupDef, CoverPointDef, CrossDef, Iff


COV_FLOW = CoverGroupDef(
    "COV-FLOW",
    (
        CoverPointDef(
            "q_channel",
            {"q0": Bin.values(0), "q1": Bin.values(1)},
            iff=Iff("event", ("q_accept", "q_hold")),
            description=(
                "[CK-FLOW, CK-ENV] Q 通道 0/1 在 SYS 上升沿 valid&&ready "
                "接受拍或 valid&&!ready 等待拍"
            ),
        ),
        CoverPointDef(
            "q_outcome",
            {"accept": Bin.values("accept"), "hold": Bin.values("hold")},
            iff=Iff("event", ("q_accept", "q_hold")),
            description=(
                "[CK-ENV] Q 握手接受与未握手保持（等待拍载荷稳定由检查器逐拍核对）"
            ),
        ),
        CoverPointDef(
            "a_source",
            {
                "s0": Bin.values(0),
                "s1": Bin.values(1),
                "s2": Bin.values(2),
                "s3": Bin.values(3),
                "s4": Bin.values(4),
                "s5": Bin.values(5),
                "s6": Bin.values(6),
                "s7": Bin.values(7),
            },
            iff=Iff.equals("event", "a_handshake"),
            description=(
                "[CK-SRC, CK-FLOW] A 握手来源 0..7 透传（8..15 位图来源待确认，保持 gap）"
            ),
        ),
        CoverPointDef(
            "a_align",
            {"aligned": Bin.values(0)},
            iff=Iff.equals("event", "a_handshake"),
            description="[CK-FLOW] A 握手地址低 6 位清零（实际观察 A address[5:0]）",
        ),
        CoverPointDef(
            "d_kind",
            {
                "single": Bin.values("single"),
                "double_first": Bin.values("double_first"),
                "double_second": Bin.values("double_second"),
                "double_gap": Bin.values("double_gap"),
            },
            iff=Iff("event", ("d_single", "d_double_first", "d_double_last", "d_gap")),
            description=(
                "[CK-FLOW] D 单拍末拍、双拍首拍/次拍末拍与双拍间隔无效拍"
            ),
        ),
        CoverPointDef(
            "d_classify_boundary",
            {
                "opcode1_short_size_single": Bin.values("opcode1_short_size_single"),
                "opcode1_size6_double": Bin.values("opcode1_size6_double"),
            },
            iff=Iff.equals("event", "d_classify"),
            description=(
                "[CK-FLOW] D 分类边界：opcode LSB=1 但 size<6 仍按单拍；"
                "opcode=1 且 size=6 按双拍（实测 D opcode/size 与派分发现在同一消费路径）"
            ),
        ),
        CoverPointDef(
            "d_source",
            {
                "s0": Bin.values(0),
                "s1": Bin.values(1),
                "s2": Bin.values(2),
                "s3": Bin.values(3),
                "s4": Bin.values(4),
                "s5": Bin.values(5),
                "s6": Bin.values(6),
                "s7": Bin.values(7),
            },
            iff=Iff("event", ("d_single", "d_double_first", "d_double_last")),
            description=(
                "[CK-SRC, CK-ENV] D 有效拍来源 0..7（已有 A 接受记录与多拍同源由检查器核对）"
            ),
        ),
        CoverPointDef(
            "r0_state",
            {"backpressure": Bin.values("backpressure"), "consume": Bin.values("consume")},
            iff=Iff.equals("event", "r0"),
            description=(
                "[CK-FLOW] R0 resp_valid&&!resp_ready 背压拍与双高消费拍（背压不扣账）"
            ),
        ),
        CoverPointDef(
            "r1_state",
            {"consume": Bin.values("consume")},
            iff=Iff.equals("event", "r1"),
            description=(
                "[CK-FLOW, CK-ENV] R1 resp_valid 每有效拍消费一次，无 ready 依赖"
            ),
        ),
        CoverPointDef(
            "count_value",
            {
                "zero": Bin.values(0),
                "one": Bin.values(1),
                "mid": Bin.range(2, 38),
                "near_limit": Bin.values(39),
                "at_limit": Bin.values(40),
            },
            iff=Iff.equals("event", "count"),
            description=(
                "[CK-FLOW] 6 位翻译账本计数 0/1/39/40 边界与中间区间（mod 64 独立账本重建）"
            ),
        ),
        CoverPointDef(
            "wait_event",
            {
                "set": Bin.values("set"),
                "clear": Bin.values("clear"),
                "empty": Bin.values("empty"),
            },
            iff=Iff.equals("event", "wait"),
            description=(
                "[CK-FLOW] 16 位等待位 A 置位、D 末拍清位与全部清空"
            ),
        ),
        CoverPointDef(
            "wait_same_source_diag",
            {"same_source_priority": Bin.values("same_source_priority")},
            iff=Iff.equals("event", "wait_diag"),
            weight=0,
            description=(
                "[CK-FLOW] 诊断点（weight=0，不计入必达目标）：同号 A 置位与 D 末拍清除同拍。"
                "合法输入域要求来源在 D 末拍释放前不复用（component_spec#P-MEM），"
                "且四个 A 产生端均受对应 waiting_resp 掩码门控（PTW.sv:798-799、"
                "HPTW.sv:223-224、LLPTW.sv:4166-4212、Bitmap.sv:2878-2892、"
                "L2TLB.sv:3098-3114/7666-7681），合规实现结构不可达；保留分布计零。"
            ),
        ),
        CoverPointDef(
            "drain_state",
            {"in_flight": Bin.values("in_flight"), "settled": Bin.values("settled")},
            iff=Iff.equals("event", "drain"),
            description=(
                "[CK-FLOW] 在途条目与全部结清（计数归零且 16 位等待位全空）"
            ),
        ),
    ),
    (
        CrossDef(
            "q_channel_x_outcome",
            ("q_channel", "q_outcome"),
            iff=Iff("event", ("q_accept", "q_hold")),
            description="[CK-FLOW, CK-ENV] Q 通道×接受/保持交叉组合",
        ),
    ),
    description=(
        "COV-FLOW: CK-FLOW/CK-ENV/CK-SRC real Q/A/D/R handshake events, "
        "6-bit count and 16-bit wait ledger states, drain completion."
    ),
)


COV_LIMIT = CoverGroupDef(
    "COV-LIMIT",
    (
        CoverPointDef(
            "grant",
            {
                "single_accept": Bin.values("single_accept"),
                "dual_ch0_only": Bin.values("dual_ch0_only"),
                "idle_no_accept": Bin.values("idle_no_accept"),
            },
            iff=Iff.equals("event", "grant"),
            description=(
                "[CK-LIMIT] 公共许可下单路接受、双路同拍有效仅通道 0 胜出与空闲拍不入账"
            ),
        ),
        CoverPointDef(
            "full_block",
            {
                "blocked_at_40": Bin.values("blocked_at_40"),
                "no_borrow_with_consume": Bin.values("no_borrow_with_consume"),
                "reopened_at_39": Bin.values("reopened_at_39"),
            },
            iff=Iff.equals("event", "limit"),
            description=(
                "[CK-LIMIT] 旧计数 40 时两路 ready 均低、同拍 R 消费不借额度、消费后 39 重开"
            ),
        ),
    ),
    description=(
        "COV-LIMIT: CK-LIMIT admission permission, dual-valid channel 0 win, "
        "count 40 block without borrowing same-cycle consume credit."
    ),
)


COV_DRAIN = CoverGroupDef(
    "COV-DRAIN",
    (
        CoverPointDef(
            "drain_trace",
            {
                "waiting": Bin.values("waiting"),
                "drained": Bin.values("drained"),
                "withdrawn": Bin.values("withdrawn"),
            },
            iff=Iff.equals("event", "trace"),
            description=(
                "[CK-SAFE] 休眠安全三轨迹：有等待、排空、撤销"
            ),
        ),
        CoverPointDef(
            "wfi_phase",
            {
                "request_sample": Bin.values("request_sample"),
                "blocked_gate": Bin.values("blocked_gate"),
                "safe_asserted": Bin.values("safe_asserted"),
            },
            iff=Iff.equals("event", "wfi"),
            description=(
                "[CK-SAFE] wfiReq 第 n 拍采样、第 n+1 拍阻发 A、第 n+2 拍 io_wfi_wfiSafe"
            ),
        ),
        CoverPointDef(
            "flush_source",
            {
                "f_valid": Bin.values("f_valid"),
                "satp_changed": Bin.values("satp_changed"),
                "vsatp_changed": Bin.values("vsatp_changed"),
                "hgatp_changed": Bin.values("hgatp_changed"),
                "virt_changed": Bin.values("virt_changed"),
            },
            iff=Iff.equals("event", "flush"),
            description=(
                "[CK-SAFE] 有效刷新来源：F 有效、satp/vsatp/hgatp 变化、priv_virtChanged"
            ),
        ),
        CoverPointDef(
            "flush_effect",
            {
                "a_suppressed": Bin.values("a_suppressed"),
                "waits_preserved": Bin.values("waits_preserved"),
                "concur_wfi_flush": Bin.values("concur_wfi_flush"),
            },
            iff=Iff.equals("event", "flush_effect"),
            description=(
                "[CK-SAFE] 刷新清账抑制 A、保留等待位排空与刷新/休眠并发"
            ),
        ),
    ),
    description=(
        "COV-DRAIN: CK-SAFE wfi two-cycle safe/gate trace (waiting, drained, "
        "withdrawn), flush sources and effects, flush+wfi concurrency."
    ),
)


COV_TAP = CoverGroupDef(
    "COV-TAP",
    (
        CoverPointDef(
            "perf_lane",
            {
                "lane_0": Bin.values(0),
                "lane_1": Bin.values(1),
                "lane_2": Bin.values(2),
                "lane_3": Bin.values(3),
                "lane_4": Bin.values(4),
                "lane_5": Bin.values(5),
                "lane_6": Bin.values(6),
                "lane_7": Bin.values(7),
                "lane_8": Bin.values(8),
                "lane_9": Bin.values(9),
                "lane_11": Bin.values(11),
                "lane_12": Bin.values(12),
                "lane_13": Bin.values(13),
                "lane_14": Bin.values(14),
                "lane_15": Bin.values(15),
                "lane_16": Bin.values(16),
                "lane_17": Bin.values(17),
                "lane_18": Bin.values(18),
            },
            iff=Iff.equals("event", "change"),
            description=(
                "[CK-TAP] io_perf_0..9、11..18 每路至少一次真实变化（两拍延迟按原索引，"
                "源事件语义由子实例探针/独立预测核对；第 10 路为 weight=0 诊断点）"
            ),
        ),
        CoverPointDef(
            "perf_lane_diag",
            {"lane_10": Bin.values(10)},
            iff=Iff.equals("event", "change_diag"),
            weight=0,
            description=(
                "[CK-TAP] 诊断点（weight=0，不计入必达目标）：第 10 路 io_perf_10 源事件"
                "在本集成结构恒 0（L2TLB.sv:12446 io_req_valid=io_req_ready&arb_valid；"
                "PtwCache.sv:35737 统计 io_req_valid & ~stageReq_ready；"
                "PtwCache.sv:44231 io_req_ready=stageReq_ready），合法激励无法变化；"
                "保留分布计零，不因复位未初始化历史命中。"
            ),
        ),
        CoverPointDef(
            "perf_history",
            {"masked": Bin.values("masked"), "steady": Bin.values("steady")},
            iff=Iff.equals("event", "history"),
            description=(
                "[CK-TAP] 复位释放后完整未复位性能延迟链历史屏蔽与稳定观测窗口"
            ),
        ),
    ),
    description=(
        "COV-TAP: CK-TAP 18 required performance lanes each change once, lane 10 "
        "is a weight=0 structural diagnostic, plus the post-reset history mask/"
        "steady observation windows."
    ),
)


COVERAGE_GROUPS = {
    "COV-FLOW": COV_FLOW,
    "COV-LIMIT": COV_LIMIT,
    "COV-DRAIN": COV_DRAIN,
    "COV-TAP": COV_TAP,
}


_FLOW_POINTS = (
    "q_channel",
    "q_outcome",
    "a_source",
    "a_align",
    "d_kind",
    "d_classify_boundary",
    "d_source",
    "r0_state",
    "r1_state",
    "count_value",
    "wait_event",
    "wait_same_source_diag",
    "drain_state",
)
_LIMIT_POINTS = ("grant", "full_block")
_DRAIN_POINTS = ("drain_trace", "wfi_phase", "flush_source", "flush_effect")
_TAP_POINTS = ("perf_lane", "perf_lane_diag", "perf_history")


def _payload(point_names, event, fields):
    """Build a complete sample mapping; irrelevant points are gated off by event."""
    payload = {name: None for name in point_names}
    payload["event"] = event
    payload.update(fields)
    return payload


def sample_q_event(group, *, channel, accepted):
    """Sample one Q0/Q1 channel event observed at a SYS rising edge."""
    if channel not in (0, 1):
        raise ValueError(f"invalid Q channel: {channel!r}")
    event = "q_accept" if accepted else "q_hold"
    outcome = "accept" if accepted else "hold"
    return group.sample(_payload(_FLOW_POINTS, event, {"q_channel": channel, "q_outcome": outcome}))


def sample_a_handshake(group, *, source, addr_low6):
    """Sample one accepted A memory request handshake."""
    if source not in range(8):
        raise ValueError(f"A source outside confirmed 0..7 domain: {source!r}")
    if addr_low6 != 0:
        raise ValueError(f"A address low 6 bits must be zero, got {addr_low6!r}")
    return group.sample(
        _payload(_FLOW_POINTS, "a_handshake", {"a_source": source, "a_align": addr_low6})
    )


def sample_d_beat(group, *, kind, source=None):
    """Sample one D beat; kind is single/double_first/double_second/double_gap."""
    events = {
        "single": "d_single",
        "double_first": "d_double_first",
        "double_second": "d_double_last",
        "double_gap": "d_gap",
    }
    if kind not in events:
        raise ValueError(f"invalid D beat kind: {kind!r}")
    fields = {"d_kind": kind}
    if source is not None:
        if source not in range(8):
            raise ValueError(f"D source outside confirmed 0..7 domain: {source!r}")
        fields["d_source"] = source
    return group.sample(_payload(_FLOW_POINTS, events[kind], fields))


def sample_r0_event(group, *, consumed):
    """Sample one R0 response beat: consumed (valid&&ready) or backpressure."""
    state = "consume" if consumed else "backpressure"
    return group.sample(_payload(_FLOW_POINTS, "r0", {"r0_state": state}))


def sample_r1_event(group):
    """Sample one R1 valid beat (always consumed, no ready input)."""
    return group.sample(_payload(_FLOW_POINTS, "r1", {"r1_state": "consume"}))


def sample_d_classify(group, *, kind):
    """Sample one D beat classification boundary observation."""
    if kind not in ("opcode1_short_size_single", "opcode1_size6_double"):
        raise ValueError(f"invalid D classification kind: {kind!r}")
    return group.sample(_payload(_FLOW_POINTS, "d_classify", {"d_classify_boundary": kind}))


def sample_count_value(group, *, count):
    """Sample the independent 6-bit translation ledger count value."""
    return group.sample(_payload(_FLOW_POINTS, "count", {"count_value": count}))


def sample_wait_event(group, *, kind):
    """Sample a wait-bit ledger event: set/clear/same_source_priority/empty."""
    if kind == "same_source_priority":
        return group.sample(
            _payload(_FLOW_POINTS, "wait_diag", {"wait_same_source_diag": kind})
        )
    if kind not in ("set", "clear", "empty"):
        raise ValueError(f"invalid wait event: {kind!r}")
    return group.sample(_payload(_FLOW_POINTS, "wait", {"wait_event": kind}))


def sample_drain_state(group, *, state):
    """Sample the in-flight/settled drain state."""
    if state not in ("in_flight", "settled"):
        raise ValueError(f"invalid drain state: {state!r}")
    return group.sample(_payload(_FLOW_POINTS, "drain", {"drain_state": state}))


def sample_limit_grant(group, *, outcome):
    """Sample a CK-LIMIT admission observation."""
    if outcome not in ("single_accept", "dual_ch0_only", "idle_no_accept"):
        raise ValueError(f"invalid limit grant outcome: {outcome!r}")
    return group.sample(_payload(_LIMIT_POINTS, "grant", {"grant": outcome}))


def sample_limit_full(group, *, outcome):
    """Sample a CK-LIMIT count=40 boundary observation."""
    if outcome not in ("blocked_at_40", "no_borrow_with_consume", "reopened_at_39"):
        raise ValueError(f"invalid limit full outcome: {outcome!r}")
    return group.sample(_payload(_LIMIT_POINTS, "limit", {"full_block": outcome}))


def sample_drain_trace(group, *, trace):
    """Sample one CK-SAFE wfi trace: waiting/drained/withdrawn."""
    if trace not in ("waiting", "drained", "withdrawn"):
        raise ValueError(f"invalid drain trace: {trace!r}")
    return group.sample(_payload(_DRAIN_POINTS, "trace", {"drain_trace": trace}))


def sample_wfi_phase(group, *, phase):
    """Sample one wfiReq/blocked/safe phase observation."""
    if phase not in ("request_sample", "blocked_gate", "safe_asserted"):
        raise ValueError(f"invalid wfi phase: {phase!r}")
    return group.sample(_payload(_DRAIN_POINTS, "wfi", {"wfi_phase": phase}))


def sample_flush_source(group, *, source):
    """Sample one effective flush source observation."""
    if source not in (
        "f_valid",
        "satp_changed",
        "vsatp_changed",
        "hgatp_changed",
        "virt_changed",
    ):
        raise ValueError(f"invalid flush source: {source!r}")
    return group.sample(_payload(_DRAIN_POINTS, "flush", {"flush_source": source}))


def sample_flush_effect(group, *, effect):
    """Sample one flush effect observation."""
    if effect not in ("a_suppressed", "waits_preserved", "concur_wfi_flush"):
        raise ValueError(f"invalid flush effect: {effect!r}")
    return group.sample(_payload(_DRAIN_POINTS, "flush_effect", {"flush_effect": effect}))


def sample_perf_change(group, *, lane):
    """Sample a value change on one of the 19 performance output lanes."""
    if lane not in range(19):
        raise ValueError(f"invalid performance lane: {lane!r}")
    if lane == 10:
        return group.sample(
            _payload(_TAP_POINTS, "change_diag", {"perf_lane_diag": lane})
        )
    return group.sample(_payload(_TAP_POINTS, "change", {"perf_lane": lane}))


def sample_perf_history(group, *, phase):
    """Sample the post-reset history mask/steady observation window."""
    if phase not in ("masked", "steady"):
        raise ValueError(f"invalid perf history phase: {phase!r}")
    return group.sample(_payload(_TAP_POINTS, "history", {"perf_history": phase}))


class CoverageModel:
    """Instantiated formal coverage groups and their declared sampling entries."""

    def __init__(self, prefix="l2tlbwrapper"):
        self.flow = COV_FLOW.instantiate(f"{prefix}.COV-FLOW")
        self.limit = COV_LIMIT.instantiate(f"{prefix}.COV-LIMIT")
        self.drain = COV_DRAIN.instantiate(f"{prefix}.COV-DRAIN")
        self.tap = COV_TAP.instantiate(f"{prefix}.COV-TAP")

    @property
    def groups(self):
        return (self.flow, self.limit, self.drain, self.tap)

    def sample_q_event(self, **kwargs):
        return sample_q_event(self.flow, **kwargs)

    def sample_a_handshake(self, **kwargs):
        return sample_a_handshake(self.flow, **kwargs)

    def sample_d_beat(self, **kwargs):
        return sample_d_beat(self.flow, **kwargs)

    def sample_d_classify(self, **kwargs):
        return sample_d_classify(self.flow, **kwargs)

    def sample_r0_event(self, **kwargs):
        return sample_r0_event(self.flow, **kwargs)

    def sample_r1_event(self):
        return sample_r1_event(self.flow)

    def sample_count_value(self, **kwargs):
        return sample_count_value(self.flow, **kwargs)

    def sample_wait_event(self, **kwargs):
        return sample_wait_event(self.flow, **kwargs)

    def sample_drain_state(self, **kwargs):
        return sample_drain_state(self.flow, **kwargs)

    def sample_limit_grant(self, **kwargs):
        return sample_limit_grant(self.limit, **kwargs)

    def sample_limit_full(self, **kwargs):
        return sample_limit_full(self.limit, **kwargs)

    def sample_drain_trace(self, **kwargs):
        return sample_drain_trace(self.drain, **kwargs)

    def sample_wfi_phase(self, **kwargs):
        return sample_wfi_phase(self.drain, **kwargs)

    def sample_flush_source(self, **kwargs):
        return sample_flush_source(self.drain, **kwargs)

    def sample_flush_effect(self, **kwargs):
        return sample_flush_effect(self.drain, **kwargs)

    def sample_perf_change(self, **kwargs):
        return sample_perf_change(self.tap, **kwargs)

    def sample_perf_history(self, **kwargs):
        return sample_perf_history(self.tap, **kwargs)


def instantiate_coverage(prefix="l2tlbwrapper"):
    """Create one fresh set of formal coverage group instances for a run."""
    return CoverageModel(prefix=prefix)
