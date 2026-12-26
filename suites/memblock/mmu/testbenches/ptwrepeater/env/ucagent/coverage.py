"""PTWRepeaterNB functional coverage model.

设计依据：ut_project/docs/spec/design/PTWRepeaterNB.md（行为组 FG-*、要求 R-*、检查点 CK-*）
与 PTWRepeaterNB/component_spec.md#Coverage Summary（COV-DATA / COV-WAIT / COV-DROP）。
场景与矩阵依据：ut_project/docs/spec/verification/PTWRepeaterNB.md（S-* / M-*）。

正式覆盖组只统计真实观察到的端口事务；每个点或交叉的 description 以 [CK-...] 前缀声明
关联的检查点。采样入口全部为显式 manual sample 函数，由 monitor/env 在唯一消费路径中
先保存独立输入/输出快照、完成全字段比较，再调用对应函数；本文件不读取 DUT 内部寄存器。
实际接线和命中留待环境与用例阶段核验，本阶段只定义模型与采样接口。
"""

from toffee import Bin, CoverGroupDef, CoverPointDef, CrossDef, Iff


COV_DATA_DEF = CoverGroupDef(
    "cov_data",
    (
        CoverPointDef(
            "direction",
            {
                "request": Bin.values("request"),
                "response": Bin.values("response"),
            },
            description=(
                "[CK-DATA, CK-RESP] 已完成 QO 或 RO 握手的转发方向；观察对象是握手事务快照，"
                "对应 COV-DATA 的方向维（S-REQ-*、S-RESP-*）"
            ),
        ),
        CoverPointDef(
            "waited",
            {
                "no_wait": Bin.values(0),
                "waited": Bin.values(1),
            },
            description=(
                "[CK-DATA, CK-RESP] 从入口握手到出口握手之间是否经历至少一拍出口背压；"
                "对应 COV-DATA 的“是否曾等待”维，观察单位为已接受事务的完整生命周期"
            ),
        ),
        CoverPointDef(
            "s2xlate",
            {
                "mode_00": Bin.values(0),
                "mode_01": Bin.values(1),
                "mode_10": Bin.values(2),
                "mode_11": Bin.values(3),
            },
            description=(
                "[CK-DATA, CK-RESP] 握手事务锁存并逐位比较的 s2xlate 四值；对应 COV-DATA "
                "请求模式四值（S-REQ-MODES、M-REQ-MODES），响应方向同字段四值由 S-RESP-FIELDS 覆盖"
            ),
        ),
        CoverPointDef(
            "response_fault",
            {
                "no_fault": Bin.values("no_fault"),
                "s1_pf": Bin.values("s1_pf"),
                "s1_af": Bin.values("s1_af"),
                "s2_gpf": Bin.values("s2_gpf"),
                "s2_gaf": Bin.values("s2_gaf"),
                "multi_fault": Bin.values("multi_fault"),
            },
            iff=Iff.equals("direction", "response"),
            description=(
                "[CK-RESP] 响应无错、s1_pf/s1_af/s2_gpf/s2_gaf 单故障及多故障组合均按数据交付；"
                "对应 COV-DATA 响应故障分箱与 S-RESP-FAULTS（M-RESP-FAULTS），"
                "请求方向样本被 Iff 门控"
            ),
        ),
    ),
    (
        CrossDef(
            "direction_x_waited",
            ("direction", "waited"),
            description=(
                "[CK-DATA, CK-RESP] 请求/响应两向 × 无等待/曾等待四格，"
                "对应 COV-DATA 方向与是否曾等待交叉（M-REQ-SINGLE/BACKPRESSURE、"
                "M-RESP-SINGLE/BACKPRESSURE）"
            ),
        ),
    ),
    description=(
        "COV-DATA：R-REQ-DATA 与 R-RESP-DATA 的双向转发覆盖。观察点为 QO 或 RO 真实握手消费路径："
        "同一消费路径保存入口/出口快照并完成 40 位请求或 268 位响应全字段比较后采样；"
        "被清除或复位取消、从未交付的项不进入本组（忽略取消项）。"
    ),
)


COV_WAIT_DEF = CoverGroupDef(
    "cov_wait",
    (
        CoverPointDef(
            "block_direction",
            {
                "request": Bin.values("request"),
                "response": Bin.values("response"),
                "both": Bin.values("both"),
            },
            description=(
                "[CK-FULL] 满槽阻塞沿上入口 valid=1 且 ready=0 的方向分箱，两向同时受阻记为 both；"
                "对应 COV-WAIT 的“两向及同时满”交叉（S-CAP-FULL-REQ/RESP、S-CAP-BOTH-FULL）"
            ),
        ),
        CoverPointDef(
            "wait_span",
            {
                "one_cycle": Bin.values("one_cycle"),
                "multi_cycle": Bin.values("multi_cycle"),
            },
            description=(
                "[CK-FULL] 满槽入口阻塞持续一拍或多拍（按连续受阻沿计数）；"
                "对应 COV-WAIT 的出口等待一拍、多拍分箱，观察对象为各沿 valid/ready"
            ),
        ),
        CoverPointDef(
            "release_direction",
            {
                "request": Bin.values("request"),
                "response": Bin.values("response"),
                "both": Bin.values("both"),
            },
            iff=Iff.not_equals("release_direction", "none"),
            description=(
                "[CK-FULL] 满槽出口握手释放当沿，本向入口仍为 valid=1 且 ready=0（释放沿不补写新输入）；"
                "对应 COV-WAIT 的“当沿释放”分箱（S-CAP-RELEASE-REQ/RESP、S-CAP-BOTH-FULL、"
                "M-CAP-REQ/RESP-RELEASE、M-CAP-BOTH-SIMUL）；无释放沿时由 Iff 门控"
            ),
        ),
    ),
    (
        CrossDef(
            "block_direction_x_wait_span",
            ("block_direction", "wait_span"),
            description=(
                "[CK-FULL] 阻塞方向 × 等待时长交叉，含请求/响应单向与两向同时满的一拍/多拍；"
                "对应 COV-WAIT 的“两向及同时满”（M-CAP-REQ-WAIT1/WAITM、M-CAP-RESP-WAIT1/WAITM、"
                "M-CAP-BOTH-*）"
            ),
        ),
    ),
    description=(
        "COV-WAIT：R-CAPACITY 的满槽阻塞与释放时序覆盖。观察对象为四口 valid/ready 与入口受阻沿；"
        "仅在 RST 低且无到期延迟清除的合法阻塞沿采样，复位和清除沿不采样。"
        "等待只需观察不要求最终完成，但输入稳定与满槽不替换由独立断言/记分板检查。"
    ),
)


COV_STABLE_DEF = CoverGroupDef(
    "cov_stable",
    (
        CoverPointDef(
            "direction",
            {
                "request": Bin.values("request"),
                "response": Bin.values("response"),
            },
            description=(
                "[CK-STABLE] 受阻入口（valid=1 且 ready=0）的请求/响应方向；"
                "由输入侧逐拍保持断言配合，对应 S-STABLE-REQ/RESP"
            ),
        ),
        CoverPointDef(
            "span",
            {
                "one_cycle": Bin.values("one_cycle"),
                "multi_cycle": Bin.values("multi_cycle"),
            },
            description=(
                "[CK-STABLE] 受阻保持覆盖一拍与多拍；对应 R-PROTO-STABLE 与 "
                "M-STABLE-REQ/RESP-1CYC/MULTI，观察对象为入口 valid 与完整载荷的逐拍快照"
            ),
        ),
    ),
    (
        CrossDef(
            "direction_x_span",
            ("direction", "span"),
            description=(
                "[CK-STABLE] 请求/响应 × 一拍/多拍受阻保持交叉，对应 4 个 M-STABLE-* 单元"
            ),
        ),
    ),
    description=(
        "CK-STABLE / R-PROTO-STABLE / FG-API：受阻生产者保持义务由上游 TLB/PTW 承担，"
        "由独立输入侧断言逐拍检查 valid 与完整载荷稳定，DUT 输出不是该义务的证据。"
        "覆盖组只统计已观察并比较的合法受阻保持；违例计入断言失败，不解释为通过。"
        "对应 component_spec 中 CK-STABLE 的 COV-WAIT 受阻观察。"
    ),
)


COV_CLEAR_DEF = CoverGroupDef(
    "cov_clear",
    (
        CoverPointDef(
            "trigger_source",
            {
                "sfence": Bin.values("sfence"),
                "satp": Bin.values("satp"),
                "vsatp": Bin.values("vsatp"),
                "hgatp": Bin.values("hgatp"),
                "privvirt": Bin.values("privvirt"),
                "multi": Bin.values("multi"),
            },
            iff=Iff.not_equals("trigger_pattern", "async_reset"),
            description=(
                "[CK-DROP] 已确认两拍清除历史后的延迟清除来源：五路 INV 各自的单源与同拍多源；"
                "对应 COV-DROP 单源、多源分箱与 M-CLR-SRC-*、M-CLR-MULTI，异步复位事件由 Iff 门控"
            ),
        ),
        CoverPointDef(
            "trigger_pattern",
            {
                "isolated": Bin.values("isolated"),
                "consecutive": Bin.values("consecutive"),
                "async_reset": Bin.values("async_reset"),
                "post_reset_residual": Bin.values("post_reset_residual"),
            },
            description=(
                "[CK-DROP] 清除事件形态：孤立延迟清除、连续多拍高 INV 产生的连续清除沿、"
                "沿间异步复位稳定点、跨复位残留历史清除；对应 COV-DROP 连续、复位及残留事件"
                "（S-CLR-CONSEC、S-CLR-ASYNC-RESET、S-CLR-RESIDUAL）"
            ),
        ),
        CoverPointDef(
            "collision",
            {
                "no_collision": Bin.values("no_collision"),
                "empty_submit_req": Bin.values("empty_submit_req"),
                "empty_submit_resp": Bin.values("empty_submit_resp"),
                "full_blocked_req": Bin.values("full_blocked_req"),
                "full_blocked_resp": Bin.values("full_blocked_resp"),
                "exit_fire_req": Bin.values("exit_fire_req"),
                "exit_fire_resp": Bin.values("exit_fire_resp"),
            },
            description=(
                "[CK-DROP] 清除沿或复位稳定点的占用/碰撞上下文：无碰撞、空槽提交（清除优先于新增）、"
                "满槽入口受阻（清除优先于保持）、同沿出口握手（不回滚已取走项）；"
                "对应 COV-DROP 的“空槽提交、满槽受阻或取走”交叉（S-CLR-COLLIDE-*、M-CLR-*）"
            ),
        ),
    ),
    (
        CrossDef(
            "pattern_x_collision",
            ("trigger_pattern", "collision"),
            include=(
                ("isolated", "no_collision"),
                ("isolated", "empty_submit_req"),
                ("isolated", "empty_submit_resp"),
                ("isolated", "full_blocked_req"),
                ("isolated", "full_blocked_resp"),
                ("isolated", "exit_fire_req"),
                ("isolated", "exit_fire_resp"),
                ("consecutive", "no_collision"),
                ("consecutive", "empty_submit_req"),
                ("consecutive", "empty_submit_resp"),
                ("consecutive", "full_blocked_req"),
                ("consecutive", "full_blocked_resp"),
                ("consecutive", "exit_fire_req"),
                ("consecutive", "exit_fire_resp"),
                ("async_reset", "no_collision"),
                ("post_reset_residual", "no_collision"),
            ),
            description=(
                "[CK-DROP] 清除事件形态 × 占用碰撞组合；async_reset 与 post_reset_residual "
                "仅列出 no_collision：复位期间及释放后残留窗口内发起新事务受未确认的 "
                "R-RESET-REL/OPEN-ENV-01 释放协议限制，不在已确认安全序列内"
            ),
        ),
    ),
    description=(
        "COV-DROP：R-CLEAR 的延迟清除与异步复位覆盖。观察对象为清除沿前后两出口 valid、"
        "两入口 ready、入口握手与出口握手快照；清除历史未知时不预测也不采样（忽略未知历史的延迟预测）。"
        "旧项不再交付、历史排空后新项可达及复位稳定点有效性由独立模型/断言检查。"
    ),
)


SELFTEST_CONTROL_DEF = CoverGroupDef(
    "selftest_control",
    (
        CoverPointDef(
            "outcome",
            {
                "expected_accept": Bin.values("expected_accept"),
                "expected_reject": Bin.values("expected_reject"),
            },
            description="辅助自检组控制样本，用于错误算法/成对控制自检，不计入正式功能覆盖",
        ),
    ),
    description=(
        "辅助自检覆盖组：实例化时 capture=False，只在 selftest 中做局部采样与 report() 断言，"
        "不进入同轮正式功能覆盖 JSON，也不与真实 DUT 功能命中合算。"
    ),
)


COV_DATA = COV_DATA_DEF.instantiate("ptwrepeater.cov_data")
COV_WAIT = COV_WAIT_DEF.instantiate("ptwrepeater.cov_wait")
COV_STABLE = COV_STABLE_DEF.instantiate("ptwrepeater.cov_stable")
COV_CLEAR = COV_CLEAR_DEF.instantiate("ptwrepeater.cov_clear")
SELFTEST_CONTROL = SELFTEST_CONTROL_DEF.instantiate(
    "ptwrepeater.selftest.control", capture=False
)

FORMAL_COVERAGE_GROUPS = (COV_DATA, COV_WAIT, COV_STABLE, COV_CLEAR)


INV_SOURCE_NAMES = ("sfence", "satp", "vsatp", "hgatp", "privvirt")
RESPONSE_FAULT_NAMES = ("s1_pf", "s1_af", "s2_gpf", "s2_gaf")


def classify_inv_source(sfence, satp, vsatp, hgatp, privvirt):
    """Classify one INV rising-edge OR history into a COV_CLEAR trigger_source bin value."""
    bits = (int(sfence), int(satp), int(vsatp), int(hgatp), int(privvirt))
    active = [name for name, bit in zip(INV_SOURCE_NAMES, bits) if bit]
    if not active:
        raise ValueError("classify_inv_source requires at least one active INV source")
    return active[0] if len(active) == 1 else "multi"


def classify_response_fault(s1_pf, s1_af, s2_gpf, s2_gaf):
    """Classify response fault bits into a COV_DATA response_fault bin value."""
    bits = (int(s1_pf), int(s1_af), int(s2_gpf), int(s2_gaf))
    count = sum(bits)
    if count == 0:
        return "no_fault"
    if count >= 2:
        return "multi_fault"
    return RESPONSE_FAULT_NAMES[bits.index(1)]


def sample_completed_transfer(*, direction, s2xlate, waited, response_fault="no_fault"):
    """Sample COV-DATA on the unique QO/RO handshake compare path.

    Call only after the completed item's input snapshot and output snapshot were both
    captured and compared for all fields. direction is ``request`` or ``response``;
    s2xlate is the 2-bit value 0..3; waited is truthy when the item was held at the
    output for at least one blocked edge before this handshake; response_fault uses
    ``classify_response_fault``. Cancelled items are never passed to this function.
    """
    if direction not in ("request", "response"):
        raise ValueError(f"unsupported direction: {direction!r}")
    COV_DATA.sample(
        {
            "direction": direction,
            "waited": 1 if waited else 0,
            "s2xlate": int(s2xlate),
            "response_fault": response_fault,
        }
    )


def sample_wait_observation(
    *,
    blocked_request,
    blocked_response,
    request_streak,
    response_streak,
    release_direction="none",
):
    """Sample COV-WAIT for one rising edge with full-slot blocked input(s).

    Call on each sampled rising edge with reset low, no delayed clear taking effect,
    and at least one entrance where valid=1 and ready=0. ``request_streak`` and
    ``response_streak`` count consecutive blocked edges ending at this edge for each
    direction (first blocked edge is 1). ``release_direction`` is ``request``,
    ``response`` or ``both`` when an exit handshake fires on this edge while the
    corresponding entrance is still blocked, otherwise ``none``.
    """
    if not (blocked_request or blocked_response):
        return
    if blocked_request and blocked_response:
        block_direction = "both"
        streak = min(int(request_streak), int(response_streak))
    elif blocked_request:
        block_direction = "request"
        streak = int(request_streak)
    else:
        block_direction = "response"
        streak = int(response_streak)
    wait_span = "one_cycle" if streak <= 1 else "multi_cycle"
    if release_direction not in ("none", "request", "response", "both"):
        raise ValueError(f"unsupported release_direction: {release_direction!r}")
    COV_WAIT.sample(
        {
            "block_direction": block_direction,
            "wait_span": wait_span,
            "release_direction": release_direction,
        }
    )


def sample_stability_observation(
    *, direction, blocked, streak
):
    """Sample COV-STABLE for one blocked entrance on a sampled rising edge.

    Call after capturing the input snapshot for each entrance where valid=1 and
    ready=0 (reset low and no cancel). ``streak`` counts consecutive blocked edges
    ending at this edge for this direction. The separate input-side assertion must
    compare valid and the full payload against the previous blocked edge; sampling
    records the observation even if the assertion subsequently fails.
    """
    if not blocked:
        return
    if direction not in ("request", "response"):
        raise ValueError(f"unsupported direction: {direction!r}")
    COV_STABLE.sample(
        {
            "direction": direction,
            "span": "one_cycle" if int(streak) <= 1 else "multi_cycle",
        }
    )


def sample_clear_event(*, trigger_source, trigger_pattern, collision="no_collision"):
    """Sample COV-CLEAR at a verified clear edge or asynchronous reset stable point.

    Call only after the two-cycle INV history is known from independent input history
    (or reset is held stable for the asynchronous point). trigger_source is a value
    from ``classify_inv_source`` for delayed clears, or ``none`` for an async reset
    event. trigger_pattern is ``isolated``, ``consecutive``, ``async_reset`` or
    ``post_reset_residual``. collision describes this edge's observable occupancy
    context and uses the declared bin names.
    """
    if trigger_source not in INV_SOURCE_NAMES + ("multi", "none"):
        raise ValueError(f"unsupported trigger_source: {trigger_source!r}")
    if trigger_pattern not in (
        "isolated",
        "consecutive",
        "async_reset",
        "post_reset_residual",
    ):
        raise ValueError(f"unsupported trigger_pattern: {trigger_pattern!r}")
    if collision not in (
        "no_collision",
        "empty_submit_req",
        "empty_submit_resp",
        "full_blocked_req",
        "full_blocked_resp",
        "exit_fire_req",
        "exit_fire_resp",
    ):
        raise ValueError(f"unsupported collision: {collision!r}")
    COV_CLEAR.sample(
        {
            "trigger_source": trigger_source,
            "trigger_pattern": trigger_pattern,
            "collision": collision,
        }
    )


CHECKPOINT_COVERAGE = {
    "CK-STABLE": {
        "requirement": "R-PROTO-STABLE",
        "design_coverage": "COV-WAIT",
        "group": "ptwrepeater.cov_stable",
        "points": ("direction", "span", "direction_x_span"),
        "scenarios": ("S-STABLE-REQ", "S-STABLE-RESP"),
        "matrix": (
            "M-STABLE-REQ-1CYC",
            "M-STABLE-REQ-MULTI",
            "M-STABLE-RESP-1CYC",
            "M-STABLE-RESP-MULTI",
        ),
        "sample_entry": "sample_stability_observation",
    },
    "CK-DATA": {
        "requirement": "R-REQ-DATA",
        "design_coverage": "COV-DATA",
        "group": "ptwrepeater.cov_data",
        "points": ("direction", "waited", "direction_x_waited", "s2xlate"),
        "scenarios": (
            "S-REQ-SINGLE",
            "S-REQ-BACKPRESSURE",
            "S-REQ-SEQUENCE",
            "S-REQ-MODES",
        ),
        "matrix": (
            "M-REQ-SINGLE",
            "M-REQ-BACKPRESSURE",
            "M-REQ-ORDER",
            "M-REQ-MODES",
        ),
        "sample_entry": "sample_completed_transfer",
    },
    "CK-RESP": {
        "requirement": "R-RESP-DATA",
        "design_coverage": "COV-DATA",
        "group": "ptwrepeater.cov_data",
        "points": (
            "direction",
            "waited",
            "direction_x_waited",
            "s2xlate",
            "response_fault",
        ),
        "scenarios": (
            "S-RESP-SINGLE",
            "S-RESP-BACKPRESSURE",
            "S-RESP-FIELDS",
            "S-RESP-FAULTS",
            "S-RESP-INDEP",
            "S-RESP-SEQUENCE",
        ),
        "matrix": (
            "M-RESP-SINGLE",
            "M-RESP-BACKPRESSURE",
            "M-RESP-FIELDS",
            "M-RESP-FAULTS",
            "M-RESP-INDEP",
            "M-RESP-ORDER",
        ),
        "sample_entry": "sample_completed_transfer",
    },
    "CK-FULL": {
        "requirement": "R-CAPACITY",
        "design_coverage": "COV-WAIT",
        "group": "ptwrepeater.cov_wait",
        "points": (
            "block_direction",
            "wait_span",
            "block_direction_x_wait_span",
            "release_direction",
        ),
        "scenarios": (
            "S-CAP-FULL-REQ",
            "S-CAP-FULL-RESP",
            "S-CAP-RELEASE-REQ",
            "S-CAP-RELEASE-RESP",
            "S-CAP-BOTH-FULL",
            "S-CAP-INDEP-SAMEEDGE",
            "S-CAP-NO-PASSTHROUGH",
            "S-CAP-EMPTY",
        ),
        "matrix": (
            "M-CAP-REQ-WAIT1",
            "M-CAP-REQ-WAITM",
            "M-CAP-RESP-WAIT1",
            "M-CAP-RESP-WAITM",
            "M-CAP-REQ-RELEASE",
            "M-CAP-RESP-RELEASE",
            "M-CAP-BOTH-QFIRST",
            "M-CAP-BOTH-RFIRST",
            "M-CAP-BOTH-SIMUL",
            "M-CAP-INDEP-SAMEEDGE",
            "M-CAP-NO-READY-PATH",
            "M-CAP-NO-DATA-PATH",
            "M-CAP-EMPTY",
        ),
        "sample_entry": "sample_wait_observation",
    },
    "CK-DROP": {
        "requirement": "R-CLEAR",
        "design_coverage": "COV-DROP",
        "group": "ptwrepeater.cov_clear",
        "points": (
            "trigger_source",
            "trigger_pattern",
            "collision",
            "pattern_x_collision",
        ),
        "scenarios": (
            "S-CLR-SINGLE-SRC",
            "S-CLR-MULTI-SRC",
            "S-CLR-CONSEC",
            "S-CLR-WINDOW",
            "S-CLR-COLLIDE-EMPTY",
            "S-CLR-COLLIDE-FULL",
            "S-CLR-COLLIDE-EXIT",
            "S-CLR-ASYNC-RESET",
            "S-CLR-RESIDUAL",
            "S-CLR-NOREVIVE",
        ),
        "matrix": (
            "M-CLR-SRC-SFENCE",
            "M-CLR-SRC-SATP",
            "M-CLR-SRC-VSATP",
            "M-CLR-SRC-HGATP",
            "M-CLR-SRC-PRIVVIRT",
            "M-CLR-MULTI",
            "M-CLR-CONSEC",
            "M-CLR-WINDOW",
            "M-CLR-EMPTY-REQ",
            "M-CLR-EMPTY-RESP",
            "M-CLR-FULL-REQ",
            "M-CLR-FULL-RESP",
            "M-CLR-EXIT-REQ",
            "M-CLR-EXIT-RESP",
            "M-CLR-ASYNC-RESET",
            "M-CLR-RESIDUAL",
            "M-CLR-NOREVIVE",
        ),
        "sample_entry": "sample_clear_event",
    },
}


UNCOVERED_CHECKPOINTS = {
    "CK-RESET-REL": {
        "requirement": "R-RESET-REL",
        "scenarios": ("S-RST-REL",),
        "matrix": ("M-RST-REL",),
        "reason": (
            "R-RESET-REL 为 open（OPEN-ENV-01 缺少复位释放相对上升沿窗口与恢复/重发协议），"
            "S-RST-REL deferred、M-RST-REL gap；没有 planned 单元，不建立正式覆盖 bin 或伪造命中"
        ),
    },
}


SAMPLING_ENTRIES = {
    "ptwrepeater.cov_data": {
        "function": "sample_completed_transfer",
        "wiring": "manual_sample_on_shared_monitor_compare_path",
        "trigger": "QO 或 RO 真实握手沿，且输入/输出快照已按独立记分队列比较",
        "observed": "已交付事务的方向、s2xlate、是否曾等待与响应故障分类",
        "excluded": "被清除或复位取消、未交付项不采样",
        "groups": COV_DATA,
    },
    "ptwrepeater.cov_wait": {
        "function": "sample_wait_observation",
        "wiring": "manual_sample_on_shared_monitor_compare_path",
        "trigger": "满槽入口 valid=1 且 ready=0 的上升沿（排除复位与到期清除沿）",
        "observed": "四口 valid/ready、入口阻塞方向与连续受阻沿计数、出口释放握手",
        "excluded": "复位沿和延迟清除沿不采样",
        "groups": COV_WAIT,
    },
    "ptwrepeater.cov_stable": {
        "function": "sample_stability_observation",
        "wiring": "manual_sample_on_shared_monitor_compare_path",
        "trigger": "入口受阻沿，输入侧断言在同一消费路径比较上一拍 valid 与完整载荷",
        "observed": "入口 valid 与载荷快照、受阻方向与连续受阻沿计数",
        "excluded": "复位或取消后的恢复沿不计入受阻保持",
        "groups": COV_STABLE,
    },
    "ptwrepeater.cov_clear": {
        "function": "sample_clear_event",
        "wiring": "manual_sample_on_shared_monitor_compare_path",
        "trigger": "两拍已知 INV 输入历史预测的清除沿，或 reset 高异步稳定点",
        "observed": "两出口 valid、两入口 ready、同沿入口/出口握手快照与清除事件形态",
        "excluded": "清除历史不足两拍时不预测清除也不采样",
        "groups": COV_CLEAR,
    },
    "ptwrepeater.selftest.control": {
        "function": "SELFTEST_CONTROL.sample",
        "wiring": "selftest_only_capture_false",
        "trigger": "仅 selftest 局部采样并检查 report()，不进入正式功能覆盖 JSON",
        "observed": "错误算法与成对控制的局部自检结果",
        "excluded": "真实 DUT 功能命中不写入本组",
        "groups": SELFTEST_CONTROL,
    },
}


__all__ = [
    "COV_DATA_DEF",
    "COV_WAIT_DEF",
    "COV_STABLE_DEF",
    "COV_CLEAR_DEF",
    "SELFTEST_CONTROL_DEF",
    "COV_DATA",
    "COV_WAIT",
    "COV_STABLE",
    "COV_CLEAR",
    "SELFTEST_CONTROL",
    "FORMAL_COVERAGE_GROUPS",
    "CHECKPOINT_COVERAGE",
    "UNCOVERED_CHECKPOINTS",
    "SAMPLING_ENTRIES",
    "classify_inv_source",
    "classify_response_fault",
    "sample_completed_transfer",
    "sample_wait_observation",
    "sample_stability_observation",
    "sample_clear_event",
]
