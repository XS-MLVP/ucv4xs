"""Functional coverage model for TLB_3.

The four formal groups correspond to COV-PIPE, COV-DATA, COV-WALK and
COV-TABLE in docs/spec/design/TLB_3.md.  This module only declares coverage
definitions and their sampling interfaces; run-time hit counts and isolated
self-check groups are produced by the real DUT environment and verified from
the same-run functional coverage report.
"""

from toffee import Bin, CoverGroupDef, CoverPointDef, CrossDef, Iff, RisingEdge

_COV_GOAL = 100.0

PIPE_COV = CoverGroupDef(
    "COV-PIPE",
    (
        CoverPointDef(
            "req_valid_0",
            {"idle": Bin.values(0), "valid": Bin.values(1)},
            description="[CK-PIPE] 路0查询有效输入采样",
        ),
        CoverPointDef(
            "req_valid_1",
            {"idle": Bin.values(0), "valid": Bin.values(1)},
            description="[CK-PIPE] 路1查询有效输入采样",
        ),
        CoverPointDef(
            "req_valid_2",
            {"idle": Bin.values(0), "valid": Bin.values(1)},
            description="[CK-PIPE] 路2查询有效输入采样",
        ),
        CoverPointDef(
            "resp_valid_0",
            {"idle": Bin.values(0), "valid": Bin.values(1)},
            description="[CK-PIPE] 路0响应有效采样",
        ),
        CoverPointDef(
            "resp_valid_1",
            {"idle": Bin.values(0), "valid": Bin.values(1)},
            description="[CK-PIPE] 路1响应有效采样",
        ),
        CoverPointDef(
            "resp_valid_2",
            {"idle": Bin.values(0), "valid": Bin.values(1)},
            description="[CK-PIPE] 路2响应有效采样",
        ),
        CoverPointDef(
            "protect_valid_0",
            {"idle": Bin.values(0), "valid": Bin.values(1)},
            description="[CK-PIPE] 路0保护有效采样",
        ),
        CoverPointDef(
            "protect_valid_1",
            {"idle": Bin.values(0), "valid": Bin.values(1)},
            description="[CK-PIPE] 路1保护有效采样",
        ),
        CoverPointDef(
            "protect_valid_2",
            {"idle": Bin.values(0), "valid": Bin.values(1)},
            description="[CK-PIPE] 路2保护有效采样",
        ),
        CoverPointDef(
            "resp_miss_0",
            {"hit": Bin.values(0), "miss": Bin.values(1)},
            iff=Iff.equals("resp_valid_0", 1),
            description="[CK-PIPE] 路0有效响应上的缺失标志",
        ),
        CoverPointDef(
            "resp_miss_1",
            {"hit": Bin.values(0), "miss": Bin.values(1)},
            iff=Iff.equals("resp_valid_1", 1),
            description="[CK-PIPE] 路1有效响应上的缺失标志",
        ),
        CoverPointDef(
            "resp_miss_2",
            {"hit": Bin.values(0), "miss": Bin.values(1)},
            iff=Iff.equals("resp_valid_2", 1),
            description="[CK-PIPE] 路2有效响应上的缺失标志",
        ),
        CoverPointDef(
            "pmp_mode_0",
            {"user": Bin.values(0), "supervisor": Bin.values(1), "machine": Bin.values(3)},
            description="[CK-PIPE, CK-CFG] 保护模式连续取两级延迟特权模式（U/S/M）",
        ),
        CoverPointDef(
            "sfence_valid",
            {"idle": Bin.values(0), "pulse": Bin.values(1)},
            description="[CK-CFG] 栅栏输入脉冲（经两级延迟参与失效和写门控）",
        ),
    ),
    crosses=(
        CrossDef(
            "req_valid_vector",
            ("req_valid_0", "req_valid_1", "req_valid_2"),
            description="[CK-PIPE] 三路查询有效向量（0-3 路与空拍）",
        ),
        CrossDef(
            "resp_valid_vector",
            ("resp_valid_0", "resp_valid_1", "resp_valid_2"),
            description="[CK-PIPE] 三路响应有效向量（一拍延迟与空拍撤销）",
        ),
        CrossDef(
            "protect_valid_vector",
            ("protect_valid_0", "protect_valid_1", "protect_valid_2"),
            description="[CK-PIPE] 三路保护有效向量（与响应同拍）",
        ),
    ),
    goal=_COV_GOAL,
    description="COV-PIPE / FC-PIPE / CK-PIPE: DUT 端口逐拍观察的查询、响应、保护有效向量、缺失标志、保护模式与栅栏激励。",
)

DATA_COV = CoverGroupDef(
    "COV-DATA",
    (
        CoverPointDef(
            "translation_enabled",
            {"off": Bin.values(0), "on": Bin.values(1)},
            description="[CK-DATA] 翻译使能结果（关闭直通/开启翻译）",
        ),
        CoverPointDef(
            "outcome",
            {
                "direct": Bin.values("direct"),
                "success": Bin.values("success"),
                "af": Bin.values("af"),
                "pf": Bin.values("pf"),
                "gpf": Bin.values("gpf"),
                "miss": Bin.values("miss"),
            },
            description="[CK-DATA] 有效响应结果域：直通/成功/AF/PF/GPF/缺失",
        ),
        CoverPointDef(
            "exception_type",
            {
                "none": Bin.values("none"),
                "af": Bin.values("af"),
                "pf": Bin.values("pf"),
                "gpf": Bin.values("gpf"),
            },
            iff=Iff("outcome", ("success", "af", "pf", "gpf")),
            description="[CK-EXCP] 有效非缺失响应的异常类别（成功/AF/PF/GPF，互斥）",
        ),
        CoverPointDef(
            "stage",
            {"s0": Bin.values(0), "s1": Bin.values(1), "s2": Bin.values(2), "joint": Bin.values(3)},
            description="[CK-DATA] 阶段码（0 非虚拟/1 仅VS/2 仅G/3 联合）",
        ),
        CoverPointDef(
            "mxr",
            {"off": Bin.values(0), "on": Bin.values(1)},
            description="[CK-DATA] 一级 MXR 配置观察",
        ),
        CoverPointDef(
            "page_level",
            {"l0": Bin.values(0), "l1": Bin.values(1), "l2": Bin.values(2)},
            iff=Iff("outcome", ("success", "af", "pf", "gpf")),
            description="[CK-DATA] 命中返回页级（level 0-2）",
        ),
        CoverPointDef(
            "pbmt_route",
            {
                "s1": Bin.values("s1"),
                "s2": Bin.values("s2"),
                "joint_s1_priority": Bin.values("joint_s1_priority"),
                "joint_s2_fallback": Bin.values("joint_s2_fallback"),
            },
            iff=Iff("outcome", ("success", "af", "pf", "gpf")),
            description="[CK-DATA] 内存类型来源：阶段0/1一级、阶段2二级、联合一级非零优先否则二级",
        ),
        CoverPointDef(
            "bypass_priority",
            {"table": Bin.values("table"), "bypass": Bin.values("bypass")},
            iff=Iff("outcome", ("success", "af", "pf", "gpf")),
            description="[CK-DATA, CK-WALK] 响应数据来源：表项或同拍返回旁路覆盖",
        ),
        CoverPointDef(
            "dmode",
            {"user": Bin.values("user"), "supervisor": Bin.values("supervisor"), "machine": Bin.values("machine")},
            description="[CK-DATA, CK-CFG] 响应拍两级延迟特权模式（U/S/M）",
        ),
    ),
    crosses=(
        CrossDef(
            "stage_x_mxr",
            ("stage", "mxr"),
            description="[CK-DATA] 阶段码（0-3）×MXR 交叉",
        ),
    ),
    goal=_COV_GOAL,
    description="COV-DATA / FC-DATA / CK-DATA / CK-EXCP: 有效响应事务的结果域、阶段、权限模式、页级、PBMT 来源与旁路优先级。",
)

WALK_COV = CoverGroupDef(
    "COV-WALK",
    (
        CoverPointDef(
            "walk_result",
            {
                "issued": Bin.values("issued"),
                "suppressed": Bin.values("suppressed"),
                "not_required": Bin.values("not_required"),
            },
            description="[CK-WALK, CK-BLOCK] 补查输出分类：发出/受抑/无需",
        ),
        CoverPointDef(
            "walk_kind",
            {
                "none": Bin.values("none"),
                "normal_miss": Bin.values("normal_miss"),
                "gpf_miss": Bin.values("gpf_miss"),
            },
            description="[CK-WALK] 补查触发路径：无/普通缺失/命中GPF追加缺失",
        ),
        CoverPointDef(
            "walk_get_gpa",
            {"off": Bin.values(0), "on": Bin.values(1)},
            iff=Iff.equals("walk_result", "issued"),
            description="[CK-WALK] 补查 getGpa 标志（普通缺失0/命中GPF1）",
        ),
        CoverPointDef(
            "walk_from_hw_prefetch",
            {"off": Bin.values(0), "on": Bin.values(1)},
            iff=Iff.equals("walk_result", "issued"),
            description="[CK-WALK] 补查 fromHwPrefetch 元数据",
        ),
        CoverPointDef(
            "walk_stage",
            {"s0": Bin.values(0), "s1": Bin.values(1), "s2": Bin.values(2), "joint": Bin.values(3)},
            iff=Iff.equals("walk_result", "issued"),
            description="[CK-WALK] 补查 s2xlate 阶段码（0-3）",
        ),
        CoverPointDef(
            "bypass_result",
            {
                "no_match": Bin.values("no_match"),
                "match": Bin.values("match"),
                "mismatch": Bin.values("mismatch"),
            },
            description="[CK-WALK] 返回旁路结果：无返回/匹配/逐维错配",
        ),
        CoverPointDef(
            "request_hw_prefetch",
            {"off": Bin.values(0), "on": Bin.values(1)},
            description="[CK-WALK] 查询请求 fromHwPrefetch 属性",
        ),
        CoverPointDef(
            "return_interval",
            {
                "none": Bin.values("none"),
                "same_cycle": Bin.values("same_cycle"),
                "previous_cycle": Bin.values("previous_cycle"),
                "two_or_more": Bin.values("two_or_more"),
            },
            description="[CK-WALK] 返回相对响应拍的间隔（无/同拍/前一拍/更早）",
        ),
        CoverPointDef(
            "suppression_reason",
            {
                "none": Bin.values("none"),
                "current_return": Bin.values("current_return"),
                "previous_return": Bin.values("previous_return"),
                "pending_replay": Bin.values("pending_replay"),
                "gpa_other_page_or_stage": Bin.values("gpa_other_page_or_stage"),
            },
            description="[CK-BLOCK] 补查受抑原因：当前返回/上一拍返回/非零pending重放/GPA占用异页或异阶段",
        ),
        CoverPointDef(
            "gpa_event",
            {
                "none": Bin.values("none"),
                "register_lane0": Bin.values("register_lane0"),
                "register_lane1": Bin.values("register_lane1"),
                "register_lane2": Bin.values("register_lane2"),
                "priority_select": Bin.values("priority_select"),
                "release_match_return": Bin.values("release_match_return"),
                "release_multihit": Bin.values("release_multihit"),
                "release_fast_bypass": Bin.values("release_fast_bypass"),
                "count_full": Bin.values("count_full"),
                "reset_clear": Bin.values("reset_clear"),
            },
            description="[CK-BLOCK] GPA 登记路/多路优先/释放原因/9位计数满/复位清除事件",
        ),
    ),
    crosses=(
        CrossDef(
            "return_interval_x_prefetch",
            ("return_interval", "request_hw_prefetch"),
            description="[CK-WALK] 返回间隔（无/同拍/前一拍/更早）×硬件预取交叉",
        ),
    ),
    goal=_COV_GOAL,
    description="COV-WALK / FC-WALK / CK-WALK / CK-BLOCK: 旁路匹配、补查发出与元数据、受抑原因及 GPA 生命周期观察。",
)

TABLE_COV = CoverGroupDef(
    "COV-TABLE",
    (
        CoverPointDef(
            "table_state",
            {
                "empty": Bin.values("empty"),
                "partial": Bin.values("partial"),
                "full": Bin.values("full"),
            },
            description="[CK-TABLE] 隔离重查时独立模型表状态（空/部分/满）",
        ),
        CoverPointDef(
            "requery_outcome",
            {
                "hit": Bin.values("hit"),
                "miss": Bin.values("miss"),
                "multihit_clear": Bin.values("multihit_clear"),
            },
            description="[CK-TABLE] 隔离返回历史后重查结果（命中/缺失/多命中清理）",
        ),
        CoverPointDef(
            "write_gate",
            {
                "allow": Bin.values("allow"),
                "getgpa": Bin.values("getgpa"),
                "need_gpa": Bin.values("need_gpa"),
                "sfence": Bin.values("sfence"),
                "changed": Bin.values("changed"),
            },
            description="[CK-TABLE, CK-CFG] fill 写门控判定（允许/取GPA/需GPA/栅栏/变化标志）",
        ),
        CoverPointDef(
            "invalidate_kind",
            {
                "none": Bin.values("none"),
                "sfence_broad": Bin.values("sfence_broad"),
                "sfence_page": Bin.values("sfence_page"),
                "hfencev": Bin.values("hfencev"),
                "hfenceg": Bin.values("hfenceg"),
                "changed_no_clear": Bin.values("changed_no_clear"),
                "redirect_off": Bin.values("redirect_off"),
                "same_way_overlap": Bin.values("same_way_overlap"),
            },
            description="[CK-TABLE] 失效事件分类：普通/虚拟/客户物理栅栏分支、变化标志、关闭故障刷新重定向、同拍同路写",
        ),
        CoverPointDef(
            "replace_event",
            {
                "none": Bin.values("none"),
                "empty_accept": Bin.values("empty_accept"),
                "full_replace": Bin.values("full_replace"),
                "touch_update": Bin.values("touch_update"),
                "multihit_clear": Bin.values("multihit_clear"),
            },
            description="[CK-TABLE] 回填与替换事件（空表接收/满表替换/触碰更新/多命中清理）",
        ),
        CoverPointDef(
            "reset_event",
            {
                "none": Bin.values("none"),
                "reset_clear": Bin.values("reset_clear"),
                "reset_concurrent_recover": Bin.values("reset_concurrent_recover"),
            },
            description="[CK-TABLE] 复位事件（清除/在途控制并发后恢复）",
        ),
    ),
    crosses=(
        CrossDef(
            "write_gate_x_requery",
            ("write_gate", "requery_outcome"),
            include=(
                ("allow", "hit"),
                ("getgpa", "miss"),
                ("need_gpa", "miss"),
                ("sfence", "miss"),
                ("changed", "miss"),
            ),
            description="[CK-TABLE] 写门控×隔离重查结果交叉（允许写入持久命中，门控后缺失）",
        ),
        CrossDef(
            "table_state_x_requery",
            ("table_state", "requery_outcome"),
            include=(
                ("empty", "miss"),
                ("partial", "hit"),
                ("partial", "miss"),
                ("full", "hit"),
                ("full", "miss"),
            ),
            description="[CK-TABLE] 表状态×隔离重查结果交叉（空表缺失、部分命中/缺失、满表命中/缺失）",
        ),
    ),
    goal=_COV_GOAL,
    description="COV-TABLE / FC-TABLE / CK-TABLE: 隔离返回历史后的持久命中与缺失、写门控、失效/替换/复位及控制重叠观察。",
)

FORMAL_GROUP_DEFS = {
    "COV-PIPE": PIPE_COV,
    "COV-DATA": DATA_COV,
    "COV-WALK": WALK_COV,
    "COV-TABLE": TABLE_COV,
}

COVERAGE_SAMPLING = {
    "COV-PIPE": "bind_pipe_coverage (RisingEdge capture of DUT ports)",
    "COV-DATA": "sample_data_coverage (response transaction snapshot)",
    "COV-WALK": "sample_walk_coverage (walk/bypass transaction snapshot)",
    "COV-TABLE": "sample_table_coverage (isolated requery transaction snapshot)",
}

PIPE_BIND_FIELDS = {
    "req_valid_0": "io_requestor_0_req_valid",
    "req_valid_1": "io_requestor_1_req_valid",
    "req_valid_2": "io_requestor_2_req_valid",
    "resp_valid_0": "io_requestor_0_resp_valid",
    "resp_valid_1": "io_requestor_1_resp_valid",
    "resp_valid_2": "io_requestor_2_resp_valid",
    "protect_valid_0": "io_pmp_0_valid",
    "protect_valid_1": "io_pmp_1_valid",
    "protect_valid_2": "io_pmp_2_valid",
    "resp_miss_0": "io_requestor_0_resp_bits_miss",
    "resp_miss_1": "io_requestor_1_resp_bits_miss",
    "resp_miss_2": "io_requestor_2_resp_bits_miss",
    "pmp_mode_0": "io_pmpMode_0",
    "sfence_valid": "io_sfence_valid",
}


def instantiate_coverage_groups():
    """Create the four formal groups for one real-DUT execution."""
    return {
        name: definition.instantiate(f"TLB_3.{name}", capture=True)
        for name, definition in FORMAL_GROUP_DEFS.items()
    }


def bind_pipe_coverage(group, dut, clock):
    """Bind COV-PIPE cycle sampling to the named TLB_3 DUT ports."""
    fields = {name: getattr(dut, attr) for name, attr in PIPE_BIND_FIELDS.items()}
    group.bind(trigger=RisingEdge(clock), fields=fields, strategy="auto")
    return group


def sample_data_coverage(
    group,
    *,
    translation_enabled,
    outcome,
    exception_type,
    stage,
    mxr,
    page_level,
    pbmt_route,
    bypass_priority,
    dmode,
):
    """Sample COV-DATA from one valid response transaction snapshot."""
    return group.sample(
        {
            "translation_enabled": translation_enabled,
            "outcome": outcome,
            "exception_type": exception_type,
            "stage": stage,
            "mxr": mxr,
            "page_level": page_level,
            "pbmt_route": pbmt_route,
            "bypass_priority": bypass_priority,
            "dmode": dmode,
        }
    )


def sample_walk_coverage(
    group,
    *,
    walk_result,
    walk_kind,
    walk_get_gpa,
    walk_from_hw_prefetch,
    walk_stage,
    bypass_result,
    request_hw_prefetch,
    return_interval,
    suppression_reason,
    gpa_event,
):
    """Sample COV-WALK from one response/walk/bypass transaction snapshot."""
    return group.sample(
        {
            "walk_result": walk_result,
            "walk_kind": walk_kind,
            "walk_get_gpa": walk_get_gpa,
            "walk_from_hw_prefetch": walk_from_hw_prefetch,
            "walk_stage": walk_stage,
            "bypass_result": bypass_result,
            "request_hw_prefetch": request_hw_prefetch,
            "return_interval": return_interval,
            "suppression_reason": suppression_reason,
            "gpa_event": gpa_event,
        }
    )


def sample_table_coverage(
    group,
    *,
    table_state,
    requery_outcome,
    write_gate,
    invalidate_kind,
    replace_event,
    reset_event,
):
    """Sample COV-TABLE from one isolated requery/control transaction snapshot."""
    return group.sample(
        {
            "table_state": table_state,
            "requery_outcome": requery_outcome,
            "write_gate": write_gate,
            "invalidate_kind": invalidate_kind,
            "replace_event": replace_event,
            "reset_event": reset_event,
        }
    )
