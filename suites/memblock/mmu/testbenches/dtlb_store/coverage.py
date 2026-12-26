"""TLB_2 功能覆盖模型定义与采样入口。

本模块按 TLB_2 设计规格（ut_project/docs/spec/design/TLB_2.md）与验证规格
（ut_project/docs/spec/verification/TLB_2.md）定义功能覆盖组、覆盖点、bin
和交叉，保持 FC -> CK -> 覆盖组/覆盖点可追溯。

覆盖目标（设计规格「覆盖目标」与 TLB_2/component_spec.md Coverage Summary）：
- COV-PIPE：tlb2.pipe_entry / tlb2.pipe_response / tlb2.reset / tlb2.perf
- COV-ADDR：tlb2.addr / tlb2.precheck / tlb2.match / tlb2.perm / tlb2.gpaddr
- COV-RETRY：tlb2.refill_walk / tlb2.refill_write / tlb2.refill_retry
- COV-GPA：tlb2.gpa

采样约定（每个组只使用一种采样方式）：
- tlb2.perf 是直接信号覆盖组：由 bind_perf_group(dut) 绑定到
  RisingEdge(dut.clock) 上的 io_perf_0_value / io_perf_1_value，再把该实例
  放进 Execution(backend, coverage=[...])。
- 其余组均为事务快照覆盖组：采样入口是 TLB2CoverageModel.sample_* 方法。
  环境 Monitor 在唯一消费路径（入口拍、响应拍、复位事件、写回事件、GPA
  占用事件）从真实 DUT 快照与独立输入历史计算分桶字段后调用对应 sample_*。
  这些组保留 capture=True，真实计数进入同轮功能覆盖 JSON 报告。
- 覆盖采样只回答“哪些情况出现过”，不证明结果正确；每个 CK 的对错仍由后续
  环境/用例中的 Scoreboard/ut_check 与独立模型判定。
- 尚无独立确认依据或无 planned 单元的 CK-FENCE、CK-REDIRECT、CK-ENV
  （分别对应 inferred/open 的 FC-FENCE、FC-REDIRECT、FC-ENV-BOUNDARY）
  不建立正式覆盖目标，避免在独立规范/消费者合同确认前制造命中。
- 正式组使用默认 goal=100%、bin at_least=1、weight=1，不使用 ignore；
  交叉用 include 只声明合规 DUT 在合法激励下可达的组合。命中只说明情况
  出现过，最终比较与完成义务仍由后续执行阶段核对。
"""

from toffee import (
    Bin,
    CoverGroupDef,
    CoverPointDef,
    CrossDef,
    Iff,
    Execution,
    RisingEdge,
)


# ---------------------------------------------------------------------------
# 分类辅助：供 Monitor 在同一采样路径计算分桶字段，不用于生成 expected。
# ---------------------------------------------------------------------------

_CMD_CLASS = {
    0: "load",
    1: "store",
    2: "inst",
    3: "other",
    4: "load",
    5: "store",
    6: "inst",
    7: "other",
}


def classify_cmd(cmd):
    """把 3 位命令编码映射到 TLB_2 观察类别（读/写/指令/其他）。"""
    return _CMD_CLASS[int(cmd) & 0x7]


def classify_lane_mask(valid0, valid1):
    """两路有效位转成路号掩码：0 空、1 仅路0、2 仅路1、3 双路。"""
    return (1 if valid0 else 0) | (2 if valid1 else 0)


def classify_access_class(valid0, valid1, prefetch0=0, prefetch1=0,
                          hyperinst0=0, hyperinst1=0):
    """按 P-PIPE 保护模式语义分类有效入口的访问来源。"""
    lanes = []
    if valid0:
        lanes.append((bool(prefetch0), bool(hyperinst0)))
    if valid1:
        lanes.append((bool(prefetch1), bool(hyperinst1)))
    if not lanes:
        return "none"
    if any(prefetch for prefetch, _ in lanes):
        return "hw_prefetch"
    if any(hyper for _, hyper in lanes):
        return "special_nonprefetch"
    return "normal"


# ---------------------------------------------------------------------------
# COV-PIPE / FC-PIPE / CK-INPUT：入口拍合法请求分类
# ---------------------------------------------------------------------------

PIPE_ENTRY = CoverGroupDef(
    "tlb2.pipe_entry",
    (
        CoverPointDef(
            "req_lane",
            {
                "empty": Bin.values(0),
                "lane0_only": Bin.values(1),
                "lane1_only": Bin.values(2),
                "dual": Bin.values(3),
            },
            description=(
                "[CK-INPUT] 实际激励分类：入口拍两路 req_valid 路号掩码"
                "（空/单路0/单路1/双路），采样自入口上升沿快照"
            ),
        ),
        CoverPointDef(
            "access_class",
            {
                "none": Bin.values("none"),
                "normal": Bin.values("normal"),
                "hw_prefetch": Bin.values("hw_prefetch"),
                "special_nonprefetch": Bin.values("special_nonprefetch"),
            },
            description=(
                "[CK-INPUT] 实际激励分类：有效请求访问来源类别"
                "（普通/硬件预取/非预取特殊）"
            ),
        ),
        CoverPointDef(
            "cmd_class_lane0",
            {
                "load": Bin.values("load"),
                "store": Bin.values("store"),
                "inst": Bin.values("inst"),
                "other": Bin.values("other"),
            },
            iff=Iff.equals("req_valid_0", 1),
            description="[CK-INPUT] 实际激励分类：路0合法请求命令类别",
        ),
        CoverPointDef(
            "cmd_class_lane1",
            {
                "load": Bin.values("load"),
                "store": Bin.values("store"),
                "inst": Bin.values("inst"),
                "other": Bin.values("other"),
            },
            iff=Iff.equals("req_valid_1", 1),
            description="[CK-INPUT] 实际激励分类：路1合法请求命令类别",
        ),
    ),
    (
        CrossDef(
            "lane_x_access",
            ("req_lane", "access_class"),
            include=(
                ("empty", "none"),
                ("lane0_only", "normal"),
                ("lane0_only", "hw_prefetch"),
                ("lane0_only", "special_nonprefetch"),
                ("lane1_only", "normal"),
                ("lane1_only", "hw_prefetch"),
                ("lane1_only", "special_nonprefetch"),
                ("dual", "normal"),
                ("dual", "hw_prefetch"),
                ("dual", "special_nonprefetch"),
            ),
            description=(
                "[CK-INPUT] 实际激励分类：路号与预取/特殊访问来源交叉"
                "（COV-PIPE 路号与预取）"
            ),
        ),
    ),
    description=(
        "COV-PIPE / FC-PIPE / CK-INPUT：入口拍合法请求分类；采样入口 "
        "TLB2CoverageModel.sample_pipe_entry，观察 Query 两路 "
        "req_valid/cmd/hyperinst/fromHwPrefetch 入口快照"
    ),
)


# ---------------------------------------------------------------------------
# COV-PIPE / FC-PIPE / CK-ALIGN：下一拍响应与保护侧带对齐
# ---------------------------------------------------------------------------

PIPE_RESPONSE = CoverGroupDef(
    "tlb2.pipe_response",
    (
        CoverPointDef(
            "resp_lane",
            {
                "empty": Bin.values(0),
                "lane0_only": Bin.values(1),
                "lane1_only": Bin.values(2),
                "dual": Bin.values(3),
            },
            description=(
                "[CK-ALIGN] DUT 实测：响应拍两路 resp_valid 组合"
                "（与上一拍入口逐路对齐）"
            ),
        ),
        CoverPointDef(
            "pmp_lane",
            {
                "empty": Bin.values(0),
                "lane0_only": Bin.values(1),
                "lane1_only": Bin.values(2),
                "dual": Bin.values(3),
            },
            description=(
                "[CK-ALIGN] DUT 实测：保护侧带两路 pmp_valid 组合"
                "（应与对应路 Reply 同拍）"
            ),
        ),
        CoverPointDef(
            "pmp_mode_0",
            {
                "mode0": Bin.values(0),
                "mode1": Bin.values(1),
                "mode2": Bin.values(2),
                "mode3": Bin.values(3),
            },
            iff=Iff.equals("pmp_valid_0", 1),
            description=(
                "[CK-ALIGN] DUT 实测：路0保护模式 io_pmpMode_0 取值"
                "（数据特权级延迟值或零扩展 SPVP）"
            ),
        ),
        CoverPointDef(
            "pmp_mode_1",
            {
                "mode0": Bin.values(0),
                "mode1": Bin.values(1),
                "mode2": Bin.values(2),
                "mode3": Bin.values(3),
            },
            iff=Iff.equals("pmp_valid_1", 1),
            description=(
                "[CK-ALIGN] DUT 实测：路1保护模式 io_pmpMode_1 取值"
                "（数据特权级延迟值或零扩展 SPVP）"
            ),
        ),
        CoverPointDef(
            "kill_on_response",
            {
                "no_kill": Bin.values(0),
                "kill_on_valid_response": Bin.values(1),
            },
            description=(
                "[CK-ALIGN] DUT 实测：响应拍取消与有效响应同拍观察"
                "（取消不单独屏蔽 Reply/Protect）"
            ),
        ),
        CoverPointDef(
            "resp_access_class",
            {
                "none": Bin.values("none"),
                "normal": Bin.values("normal"),
                "hw_prefetch": Bin.values("hw_prefetch"),
                "special_nonprefetch": Bin.values("special_nonprefetch"),
            },
            description=(
                "[CK-ALIGN] 实际激励分类：响应拍对应请求的访问来源类别"
                "（普通/硬件预取/非预取特殊）"
            ),
        ),
    ),
    (
        CrossDef(
            "resp_lane_x_access",
            ("resp_lane", "resp_access_class"),
            include=(
                ("empty", "none"),
                ("lane0_only", "normal"),
                ("lane0_only", "hw_prefetch"),
                ("lane0_only", "special_nonprefetch"),
                ("lane1_only", "normal"),
                ("lane1_only", "hw_prefetch"),
                ("lane1_only", "special_nonprefetch"),
                ("dual", "normal"),
                ("dual", "hw_prefetch"),
                ("dual", "special_nonprefetch"),
            ),
            description=(
                "[CK-ALIGN] 响应路号与访问类别交叉（普通/预取/特殊访问）"
            ),
        ),
        CrossDef(
            "resp_lane_x_kill",
            ("resp_lane", "kill_on_response"),
            include=(
                ("lane0_only", "no_kill"),
                ("lane0_only", "kill_on_valid_response"),
                ("lane1_only", "no_kill"),
                ("lane1_only", "kill_on_valid_response"),
                ("dual", "no_kill"),
                ("dual", "kill_on_valid_response"),
            ),
            description="[CK-ALIGN] 响应路号与响应拍取消交叉",
        ),
    ),
    description=(
        "COV-PIPE / FC-PIPE / CK-ALIGN：下一拍响应与保护侧带逐路对齐；"
        "采样入口 TLB2CoverageModel.sample_pipe_response，观察 resp_valid/"
        "pmp_valid/paddr/pmpMode/kill 与上一拍请求上下文"
    ),
)


# ---------------------------------------------------------------------------
# COV-PIPE / FC-RESET / CK-RESET：复位清零与预热恢复
# ---------------------------------------------------------------------------

RESET = CoverGroupDef(
    "tlb2.reset",
    (
        CoverPointDef(
            "reset_phase",
            {
                "idle": Bin.values("idle"),
                "inflight": Bin.values("inflight"),
            },
            description=(
                "[CK-RESET] 实际激励分类：复位发生在全空闲或在途请求期间"
            ),
        ),
        CoverPointDef(
            "reset_outcome",
            {
                "valid_cleared": Bin.values("valid_cleared"),
                "release_no_result": Bin.values("release_no_result"),
                "first_reply_after_warmup": Bin.values(
                    "first_reply_after_warmup"
                ),
            },
            description=(
                "[CK-RESET] DUT 实测：复位有效清零观察、释放后空拍无结果、"
                "预热两拍后首笔响应"
            ),
        ),
    ),
    (
        CrossDef(
            "reset_phase_x_outcome",
            ("reset_phase", "reset_outcome"),
            include=(
                ("idle", "valid_cleared"),
                ("idle", "release_no_result"),
                ("idle", "first_reply_after_warmup"),
                ("inflight", "valid_cleared"),
                ("inflight", "release_no_result"),
                ("inflight", "first_reply_after_warmup"),
            ),
            description=(
                "[CK-RESET] 空闲与在途复位均覆盖有效清零与预热后首笔恢复"
            ),
        ),
    ),
    description=(
        "COV-PIPE / FC-RESET / CK-RESET：复位有效清零、释放无结果与预热后"
        "首笔响应；采样入口 TLB2CoverageModel.sample_reset，观察 reset 期间"
        "与释放后的 resp_valid/pmp_valid/ptw_req_valid 及首笔响应"
    ),
)


# ---------------------------------------------------------------------------
# COV-PIPE / FC-PERF / CK-PERF：Events 计数（直接信号绑定）
# ---------------------------------------------------------------------------

PERF = CoverGroupDef(
    "tlb2.perf",
    (
        CoverPointDef(
            "perf_trans",
            {
                "count_0": Bin.values(0),
                "count_1": Bin.values(1),
                "count_2": Bin.values(2),
            },
            description=(
                "[CK-PERF] DUT 实测：条件拍两拍后 io_perf_0_value 翻译计数"
                "（0..2 零扩展且不累加）"
            ),
        ),
        CoverPointDef(
            "perf_walk",
            {
                "count_0": Bin.values(0),
                "count_1": Bin.values(1),
                "count_2": Bin.values(2),
            },
            description=(
                "[CK-PERF] DUT 实测：条件拍两拍后 io_perf_1_value 遍历计数"
                "（0..2 零扩展且不累加）"
            ),
        ),
    ),
    description=(
        "COV-PIPE / FC-PERF / CK-PERF：Events 计数；采样方式为信号绑定 "
        "bind_perf_group(dut)，在 RisingEdge(dut.clock) 观察 "
        "io_perf_0_value / io_perf_1_value 并登记到 Execution(backend, "
        "coverage=[...])"
    ),
)


# ---------------------------------------------------------------------------
# COV-ADDR / FC-ADDR / CK-SELECT：地址来源、模式与规范化
# ---------------------------------------------------------------------------

ADDR = CoverGroupDef(
    "tlb2.addr",
    (
        CoverPointDef(
            "addr_lane",
            {
                "lane0": Bin.values("lane0"),
                "lane1": Bin.values("lane1"),
            },
            description="[CK-SELECT] DUT 实测：有效响应所属路号",
        ),
        CoverPointDef(
            "addr_source",
            {
                "passthrough": Bin.values("passthrough"),
                "table_hit": Bin.values("table_hit"),
                "bypass_hit": Bin.values("bypass_hit"),
                "precheck_pf": Bin.values("precheck_pf"),
                "precheck_gpf": Bin.values("precheck_gpf"),
                "precheck_af": Bin.values("precheck_af"),
                "internal_miss": Bin.values("internal_miss"),
            },
            description=(
                "[CK-SELECT] DUT 实测来源分类：有效 Reply 地址来源与预检"
                "结果域（直通/表/旁路/PF/GPF/AF/内部缺失，COV-ADDR）"
            ),
        ),
        CoverPointDef(
            "translate_mode",
            {
                "disabled": Bin.values("disabled"),
                "sv39_only": Bin.values("sv39_only"),
                "sv48_only": Bin.values("sv48_only"),
                "two_stage": Bin.values("two_stage"),
            },
            description=(
                "[CK-SELECT] 实际配置分类：有效翻译模式类别"
                "（关闭/39 位族/48 位族/双阶段）"
            ),
        ),
        CoverPointDef(
            "cmd_class",
            {
                "load": Bin.values("load"),
                "store": Bin.values("store"),
                "inst": Bin.values("inst"),
                "other": Bin.values("other"),
            },
            description="[CK-SELECT] 实际激励分类：请求命令类别",
        ),
        CoverPointDef(
            "pmm_sel",
            {
                "no_mask": Bin.values("no_mask"),
                "low57": Bin.values("low57"),
                "low48": Bin.values("low48"),
            },
            description=(
                "[CK-SELECT] 实际配置分类：指针掩码选值"
                "（0/1 无掩码、2 保留低 57 位、3 保留低 48 位）"
            ),
        ),
        CoverPointDef(
            "fullva_ext",
            {
                "sign_extended": Bin.values("sign_extended"),
                "zero_extended": Bin.values("zero_extended"),
            },
            description=(
                "[CK-SELECT] 独立预期分类：规范化完整地址扩展方式"
                "（普通翻译或启用 VS 翻译时符号扩展，否则零扩展）"
            ),
        ),
    ),
    (
        CrossDef(
            "mode_x_cmd",
            ("translate_mode", "cmd_class"),
            include=(
                ("disabled", "load"),
                ("disabled", "store"),
                ("sv39_only", "load"),
                ("sv39_only", "store"),
                ("sv48_only", "load"),
                ("sv48_only", "store"),
                ("two_stage", "load"),
                ("two_stage", "store"),
            ),
            description="[CK-SELECT] 翻译模式与读写命令交叉（COV-ADDR 模式与读写）",
        ),
        CrossDef(
            "pmm_x_ext",
            ("pmm_sel", "fullva_ext"),
            include=(
                ("no_mask", "sign_extended"),
                ("no_mask", "zero_extended"),
                ("low57", "sign_extended"),
                ("low57", "zero_extended"),
                ("low48", "sign_extended"),
                ("low48", "zero_extended"),
            ),
            description="[CK-SELECT] 指针掩码选值与完整地址扩展方式交叉",
        ),
    ),
    description=(
        "COV-ADDR / FC-ADDR / CK-SELECT：地址来源与模式选择；采样入口 "
        "TLB2CoverageModel.sample_addr，逐有效响应路观察 paddr_0/fullva/"
        "pbmt_0/miss/vaNeedExt 与入口配置"
    ),
)


# ---------------------------------------------------------------------------
# COV-ADDR / FC-PRECHECK / CK-PRECHECK：完整地址预检与公开抑制
# ---------------------------------------------------------------------------

PRECHECK = CoverGroupDef(
    "tlb2.precheck",
    (
        CoverPointDef(
            "precheck_lane",
            {
                "lane0": Bin.values("lane0"),
                "lane1": Bin.values("lane1"),
            },
            description="[CK-PRECHECK] DUT 实测：有效响应所属路号",
        ),
        CoverPointDef(
            "check_state",
            {
                "disabled": Bin.values("disabled"),
                "enabled": Bin.values("enabled"),
            },
            description="[CK-PRECHECK] 实际配置分类：checkfullva 检查开关状态",
        ),
        CoverPointDef(
            "precheck_cmd",
            {
                "load": Bin.values("load"),
                "store": Bin.values("store"),
                "inst": Bin.values("inst"),
            },
            description=(
                "[CK-PRECHECK] 实际激励分类：预检交叉命令类别"
                "（指令异常位无独立导出端口，见 OB-INSTR-EXCP）"
            ),
        ),
        CoverPointDef(
            "precheck_fault",
            {
                "none": Bin.values("none"),
                "pf_l1_noncanonical": Bin.values("pf_l1_noncanonical"),
                "gpf_l2_high": Bin.values("gpf_l2_high"),
                "af_untranslated": Bin.values("af_untranslated"),
            },
            description=(
                "[CK-PRECHECK] 独立预检模型预期分类：故障类别"
                "（无故障/一级非规范 PF/仅二级高位 GPF/未翻译高位 AF）"
            ),
        ),
        CoverPointDef(
            "precheck_public",
            {
                "none": Bin.values("none"),
                "pf_ld": Bin.values("pf_ld"),
                "pf_st": Bin.values("pf_st"),
                "gpf_ld": Bin.values("gpf_ld"),
                "gpf_st": Bin.values("gpf_st"),
                "af_ld": Bin.values("af_ld"),
                "af_st": Bin.values("af_st"),
                "inst_not_observable": Bin.values("inst_not_observable"),
            },
            description=(
                "[CK-PRECHECK] DUT 实测：Reply 公开异常位类别"
                "（指令命令无独立指令异常导出位，归入 inst_not_observable）"
            ),
        ),
        CoverPointDef(
            "precheck_suppress",
            {
                "no_precheck_fault": Bin.values("no_precheck_fault"),
                "fault_public_suppressed": Bin.values(
                    "fault_public_suppressed"
                ),
            },
            description=(
                "[CK-PRECHECK] DUT 实测：预先故障压低公开 miss、"
                "isForVSnonLeafPTE 与 vaNeedExt 的观察"
            ),
        ),
    ),
    (
        CrossDef(
            "check_cmd",
            ("check_state", "precheck_cmd"),
            include=(
                ("disabled", "load"),
                ("disabled", "store"),
                ("disabled", "inst"),
                ("enabled", "load"),
                ("enabled", "store"),
                ("enabled", "inst"),
            ),
            description="[CK-PRECHECK] 检查开关与命令类别交叉",
        ),
        CrossDef(
            "check_fault",
            ("check_state", "precheck_fault"),
            include=(
                ("disabled", "none"),
                ("enabled", "none"),
                ("enabled", "pf_l1_noncanonical"),
                ("enabled", "gpf_l2_high"),
                ("enabled", "af_untranslated"),
            ),
            description="[CK-PRECHECK] 检查开关与预检故障类别交叉",
        ),
    ),
    description=(
        "COV-ADDR / FC-PRECHECK / CK-PRECHECK：完整地址预检故障及公开抑制；"
        "采样入口 TLB2CoverageModel.sample_precheck，逐有效响应路观察 "
        "pf/gpf/af/vaNeedExt/miss/isForVSnonLeafPTE 与 checkfullva 配置"
    ),
)


# ---------------------------------------------------------------------------
# COV-ADDR / FC-MATCH / CK-MATCH：广播匹配与旁路优先级
# ---------------------------------------------------------------------------

MATCH = CoverGroupDef(
    "tlb2.match",
    (
        CoverPointDef(
            "match_lane",
            {
                "lane0": Bin.values("lane0"),
                "lane1": Bin.values("lane1"),
            },
            description="[CK-MATCH] DUT 实测：有效响应所属路号",
        ),
        CoverPointDef(
            "match_result",
            {
                "no_valid_broadcast": Bin.values("no_valid_broadcast"),
                "match_s1_leaf": Bin.values("match_s1_leaf"),
                "match_s1_superpage": Bin.values("match_s1_superpage"),
                "match_s2": Bin.values("match_s2"),
                "match_global_asid_exempt": Bin.values(
                    "match_global_asid_exempt"
                ),
                "mismatch_stage": Bin.values("mismatch_stage"),
                "mismatch_vmid": Bin.values("mismatch_vmid"),
                "mismatch_asid": Bin.values("mismatch_asid"),
                "mismatch_tag": Bin.values("mismatch_tag"),
            },
            description=(
                "[CK-MATCH] 独立广播历史模型分类：广播匹配条件分支"
                "（阶段/标签/页级/ASID 全局豁免/VMID/无有效广播）"
            ),
        ),
        CoverPointDef(
            "write_only_state",
            {
                "no_write": Bin.values("no_write"),
                "write_and_bypass": Bin.values("write_and_bypass"),
                "write_without_bypass": Bin.values("write_without_bypass"),
                "bypass_without_write": Bin.values("bypass_without_write"),
            },
            description=(
                "[CK-MATCH] 独立广播历史模型分类：广播写表与旁路选择组合"
                "（写表并非旁路必要条件）"
            ),
        ),
        CoverPointDef(
            "priority_result",
            {
                "bypass_over_table": Bin.values("bypass_over_table"),
                "bypass_only": Bin.values("bypass_only"),
                "table_only": Bin.values("table_only"),
                "no_source": Bin.values("no_source"),
            },
            description=(
                "[CK-MATCH] DUT 实测来源分类：旁路优先于表命中与单纯命中"
            ),
        ),
    ),
    (
        CrossDef(
            "match_x_priority",
            ("match_result", "priority_result"),
            include=(
                ("match_s1_leaf", "bypass_over_table"),
                ("match_s1_superpage", "bypass_over_table"),
                ("match_s2", "bypass_only"),
                ("match_global_asid_exempt", "bypass_only"),
                ("match_s1_leaf", "bypass_only"),
                ("mismatch_tag", "table_only"),
                ("no_valid_broadcast", "table_only"),
                ("no_valid_broadcast", "no_source"),
            ),
            description="[CK-MATCH] 广播匹配分支与旁路优先级交叉",
        ),
    ),
    description=(
        "COV-ADDR / FC-MATCH / CK-MATCH：广播匹配与旁路优先；采样入口 "
        "TLB2CoverageModel.sample_match，逐有效响应路观察 paddr_0/pbmt_0/"
        "异常位/miss 与同拍 Return 广播历史"
    ),
)


# ---------------------------------------------------------------------------
# COV-ADDR / FC-PERM / CK-PERM：权限、异常优先级与 PBMT
# ---------------------------------------------------------------------------

PERM = CoverGroupDef(
    "tlb2.perm",
    (
        CoverPointDef(
            "perm_lane",
            {
                "lane0": Bin.values("lane0"),
                "lane1": Bin.values("lane1"),
            },
            description="[CK-PERM] DUT 实测：有效响应所属路号",
        ),
        CoverPointDef(
            "perm_cmd",
            {
                "load": Bin.values("load"),
                "store": Bin.values("store"),
                "inst": Bin.values("inst"),
            },
            description="[CK-PERM] 实际激励分类：权限检查命令类别",
        ),
        CoverPointDef(
            "perm_result",
            {
                "allowed": Bin.values("allowed"),
                "page_fault": Bin.values("page_fault"),
                "guest_page_fault": Bin.values("guest_page_fault"),
                "access_fault": Bin.values("access_fault"),
                "inst_not_observable": Bin.values("inst_not_observable"),
            },
            description=(
                "[CK-PERM] DUT 实测：Reply 公开权限结果域"
                "（允许/PF/GPF/AF；指令异常位无导出归入 inst_not_observable）"
            ),
        ),
        CoverPointDef(
            "perm_cause",
            {
                "allow_all": Bin.values("allow_all"),
                "pf_perm": Bin.values("pf_perm"),
                "pf_ad": Bin.values("pf_ad"),
                "gpf_perm": Bin.values("gpf_perm"),
                "gpf_ad": Bin.values("gpf_ad"),
                "af_fault": Bin.values("af_fault"),
            },
            description=(
                "[CK-PERM] 独立权限模型预期分类：允许/权限不足/AD 缺失/"
                "客户故障/访问故障原因"
            ),
        ),
        CoverPointDef(
            "perm_priority",
            {
                "normal": Bin.values("normal"),
                "af_suppresses_pf": Bin.values("af_suppresses_pf"),
                "pf_suppresses_gpf": Bin.values("pf_suppresses_gpf"),
                "fake_or_nonleaf_l1_suppressed": Bin.values(
                    "fake_or_nonleaf_l1_suppressed"
                ),
            },
            description=(
                "[CK-PERM] 独立权限模型分类：异常优先级与一级伪页/非叶抑制"
            ),
        ),
        CoverPointDef(
            "perm_pbmt",
            {
                "pbmt_0": Bin.values(0),
                "pbmt_1": Bin.values(1),
                "pbmt_2": Bin.values(2),
                "pbmt_3": Bin.values(3),
            },
            description="[CK-PERM] DUT 实测：Reply pbmt_0 取值",
        ),
        CoverPointDef(
            "perm_pbmt_path",
            {
                "single_stage": Bin.values("single_stage"),
                "two_stage_s1_nonzero": Bin.values("two_stage_s1_nonzero"),
                "two_stage_s1_zero_s2": Bin.values("two_stage_s1_zero_s2"),
                "translation_off": Bin.values("translation_off"),
            },
            description=(
                "[CK-PERM] 独立配置/模型分类：PBMT 选择来源路径"
                "（单阶段/双阶段一级非零优先/二级回退/翻译关闭置零）"
            ),
        ),
        CoverPointDef(
            "nonleaf_state",
            {
                "leaf_or_normal": Bin.values("leaf_or_normal"),
                "nonleaf_vs_pte": Bin.values("nonleaf_vs_pte"),
            },
            description=(
                "[CK-PERM] DUT 实测：isForVSnonLeafPTE 公开非叶指示观察"
            ),
        ),
    ),
    (
        CrossDef(
            "cmd_x_result",
            ("perm_cmd", "perm_result"),
            include=(
                ("load", "allowed"),
                ("load", "page_fault"),
                ("load", "guest_page_fault"),
                ("load", "access_fault"),
                ("store", "allowed"),
                ("store", "page_fault"),
                ("store", "guest_page_fault"),
                ("store", "access_fault"),
            ),
            description="[CK-PERM] 读写命令与公开权限结果域交叉",
        ),
    ),
    description=(
        "COV-ADDR / FC-PERM / CK-PERM：权限、优先级与 PBMT；采样入口 "
        "TLB2CoverageModel.sample_perm，逐有效响应路观察 gpf/pf/af/"
        "pbmt_0/isForVSnonLeafPTE 与延迟权限配置"
    ),
)


# ---------------------------------------------------------------------------
# COV-RETRY / FC-REFILL / CK-REFILL：Walk 发出与抑制
# ---------------------------------------------------------------------------

REFILL_WALK = CoverGroupDef(
    "tlb2.refill_walk",
    (
        CoverPointDef(
            "walk_lane",
            {
                "lane0": Bin.values("lane0"),
                "lane1": Bin.values("lane1"),
            },
            description="[CK-REFILL] DUT 实测：Walk 对应响应路号",
        ),
        CoverPointDef(
            "walk_issue",
            {
                "no_internal_miss": Bin.values("no_internal_miss"),
                "walk_issued_normal": Bin.values("walk_issued_normal"),
                "walk_issued_prefetch": Bin.values("walk_issued_prefetch"),
                "walk_issued_getgpa": Bin.values("walk_issued_getgpa"),
                "suppressed_cancel": Bin.values("suppressed_cancel"),
                "suppressed_match": Bin.values("suppressed_match"),
                "suppressed_gpa_occupy": Bin.values(
                    "suppressed_gpa_occupy"
                ),
            },
            description=(
                "[CK-REFILL] DUT 实测与独立模型分类：内部缺失对应响应拍 "
                "Walk 发出与抑制（冷缺失发出/取消抑制/广播匹配抑制/"
                "占用受阻/预取/GPF 补取；COV-RETRY）"
            ),
        ),
        CoverPointDef(
            "walk_getgpa",
            {
                "low": Bin.values(0),
                "high": Bin.values(1),
            },
            iff=Iff.equals("walk_valid", 1),
            description="[CK-REFILL] DUT 实测：有效 Walk 的 getGpa 负载字段",
        ),
        CoverPointDef(
            "walk_prefetch",
            {
                "low": Bin.values(0),
                "high": Bin.values(1),
            },
            iff=Iff.equals("walk_valid", 1),
            description=(
                "[CK-REFILL] DUT 实测：有效 Walk 的 fromHwPrefetch 负载字段"
            ),
        ),
        CoverPointDef(
            "walk_s2xlate",
            {
                "none": Bin.values(0),
                "vs_only": Bin.values(1),
                "s2_only": Bin.values(2),
                "two_stage": Bin.values(3),
            },
            iff=Iff.equals("walk_valid", 1),
            description=(
                "[CK-REFILL] DUT 实测：有效 Walk 的 s2xlate 阶段负载字段"
            ),
        ),
    ),
    (
        CrossDef(
            "walk_lane_x_issue",
            ("walk_lane", "walk_issue"),
            include=(
                ("lane0", "no_internal_miss"),
                ("lane1", "no_internal_miss"),
                ("lane0", "walk_issued_normal"),
                ("lane1", "walk_issued_normal"),
                ("lane0", "suppressed_cancel"),
                ("lane1", "suppressed_cancel"),
                ("lane0", "suppressed_match"),
                ("lane1", "suppressed_match"),
            ),
            description="[CK-REFILL] 路号与 Walk 发出/取消/匹配抑制交叉",
        ),
    ),
    description=(
        "COV-RETRY / FC-REFILL / CK-REFILL：Walk 发出与抑制；采样入口 "
        "TLB2CoverageModel.sample_refill_walk，在与 Reply 同拍的响应拍观察 "
        "io_ptw_req_*_valid/vpn/s2xlate/getGpa/fromHwPrefetch"
    ),
)


# ---------------------------------------------------------------------------
# COV-RETRY / FC-REFILL / CK-REFILL：普通回填写使能与 Fence/Return 冲突
# ---------------------------------------------------------------------------

REFILL_WRITE = CoverGroupDef(
    "tlb2.refill_write",
    (
        CoverPointDef(
            "return_valid",
            {
                "absent": Bin.values("absent"),
                "present": Bin.values("present"),
            },
            description=(
                "[CK-REFILL] 实际激励分类：单路 Return 广播 valid 状态"
            ),
        ),
        CoverPointDef(
            "fence_delayed",
            {
                "absent": Bin.values("absent"),
                "present": Bin.values("present"),
            },
            description=(
                "[CK-REFILL] 实际激励分类：延迟两拍后的 Fence 有效状态"
            ),
        ),
        CoverPointDef(
            "write_state",
            {
                "no_return_broadcast": Bin.values("no_return_broadcast"),
                "write_committed": Bin.values("write_committed"),
                "blocked_precheck_ineligible": Bin.values(
                    "blocked_precheck_ineligible"
                ),
                "blocked_gpa_need": Bin.values("blocked_gpa_need"),
                "blocked_fence_conflict": Bin.values(
                    "blocked_fence_conflict"
                ),
                "blocked_csr_change": Bin.values("blocked_csr_change"),
            },
            description=(
                "[CK-REFILL] 独立回填模型与重查观察分类：普通广播写表使能"
                "与阻断（含补取广播不可写、GPA 需求、失效/回填冲突、"
                "CSR 变化位；COV-RETRY 写入受阻）"
            ),
        ),
    ),
    (
        CrossDef(
            "fence_x_return",
            ("fence_delayed", "return_valid"),
            include=(
                ("absent", "absent"),
                ("absent", "present"),
                ("present", "absent"),
                ("present", "present"),
            ),
            description=(
                "[CK-REFILL] 延迟 Fence 与 Return 广播交叉（COV-RETRY）"
            ),
        ),
    ),
    description=(
        "COV-RETRY / FC-REFILL / CK-REFILL：普通回填写使能与失效冲突；"
        "采样入口 TLB2CoverageModel.sample_refill_write，逐拍观察 "
        "io_ptw_resp_valid、延迟 Fence 与 CSR 变化位，并以重查结果确认写表"
    ),
)


# ---------------------------------------------------------------------------
# COV-RETRY / FC-REFILL / CK-REFILL：广播/失效后重查
# ---------------------------------------------------------------------------

REFILL_RETRY = CoverGroupDef(
    "tlb2.refill_retry",
    (
        CoverPointDef(
            "retry_lane",
            {
                "lane0": Bin.values("lane0"),
                "lane1": Bin.values("lane1"),
            },
            description="[CK-REFILL] DUT 实测：重查响应所属路号",
        ),
        CoverPointDef(
            "retry_outcome",
            {
                "retry_hit": Bin.values("retry_hit"),
                "retry_miss": Bin.values("retry_miss"),
            },
            description=(
                "[CK-REFILL] DUT 实测：广播回填或延迟失效后重查命中与缺失"
            ),
        ),
    ),
    description=(
        "COV-RETRY / FC-REFILL / CK-REFILL：广播/失效后重查；采样入口 "
        "TLB2CoverageModel.sample_refill_retry，逐重查响应路观察命中或缺失"
    ),
)


# ---------------------------------------------------------------------------
# COV-GPA / FC-GPA / CK-GPA：GPA 补取占用、ROB 匹配与释放重试
# ---------------------------------------------------------------------------

GPA = CoverGroupDef(
    "tlb2.gpa",
    (
        CoverPointDef(
            "gpa_lane",
            {
                "lane0": Bin.values("lane0"),
                "lane1": Bin.values("lane1"),
            },
            description="[CK-GPA] DUT 实测：响应/占用事件所属路号",
        ),
        CoverPointDef(
            "gpa_getflag",
            {
                "no_walk": Bin.values("no_walk"),
                "cold_miss_getgpa_low": Bin.values("cold_miss_getgpa_low"),
                "hit_gpf_getgpa_high": Bin.values("hit_gpf_getgpa_high"),
            },
            description=(
                "[CK-GPA] DUT 实测与模型分类：Walk getGpa 补取位"
                "（冷缺失为低、命中客户故障为高；COV-GPA 冷缺失/命中补取）"
            ),
        ),
        CoverPointDef(
            "gpa_occupy",
            {
                "idle": Bin.values("idle"),
                "allocated_hit_gpf": Bin.values("allocated_hit_gpf"),
                "blocked_other_page": Bin.values("blocked_other_page"),
                "blocked_other_stage": Bin.values("blocked_other_stage"),
                "release_matched_broadcast": Bin.values(
                    "release_matched_broadcast"
                ),
                "release_matched_redirect": Bin.values(
                    "release_matched_redirect"
                ),
                "release_count_full": Bin.values("release_count_full"),
                "release_multi_hit": Bin.values("release_multi_hit"),
                "retry_after_release": Bin.values("retry_after_release"),
            },
            description=(
                "[CK-GPA] 独立占用模型与端口序列间接观察：GPA 占用、异页/"
                "异阶段受阻、各释放条件与释放后重试（COV-GPA 受阻/重试）"
            ),
        ),
        CoverPointDef(
            "rob_state",
            {
                "rob_matched": Bin.values("rob_matched"),
                "rob_not_matched": Bin.values("rob_not_matched"),
                "cmd_inst_low2_is_2": Bin.values("cmd_inst_low2_is_2"),
                "dual_candidate_lane1_recorded": Bin.values(
                    "dual_candidate_lane1_recorded"
                ),
            },
            description=(
                "[CK-GPA] 独立模型与端口序列分类：补取候选 ROB 三字段匹配、"
                "指令低两位为 2 免匹配、双候选取路 1 记录"
            ),
        ),
        CoverPointDef(
            "redirect_state",
            {
                "no_redirect": Bin.values("no_redirect"),
                "redirect_matched": Bin.values("redirect_matched"),
                "redirect_unmatched": Bin.values("redirect_unmatched"),
            },
            description=(
                "[CK-GPA] DUT 实测与配置分类：同拍重定向与 GPA 占用 ROB 标识"
                "匹配/不匹配（内部占用与计数仅间接观察）"
            ),
        ),
    ),
    (
        CrossDef(
            "rob_x_redirect",
            ("rob_state", "redirect_state"),
            include=(
                ("rob_matched", "no_redirect"),
                ("rob_matched", "redirect_unmatched"),
                ("rob_not_matched", "no_redirect"),
                ("rob_not_matched", "redirect_matched"),
                ("cmd_inst_low2_is_2", "no_redirect"),
                ("cmd_inst_low2_is_2", "redirect_matched"),
                ("dual_candidate_lane1_recorded", "no_redirect"),
            ),
            description=(
                "[CK-GPA] ROB 匹配与重定向交叉（COV-GPA ROB 匹配与重定向）"
            ),
        ),
    ),
    description=(
        "COV-GPA / FC-GPA / CK-GPA：GPA 补取占用、ROB 匹配与释放重试；"
        "采样入口 TLB2CoverageModel.sample_gpa，在响应拍与占用事件观察 "
        "io_ptw_req_*_valid/getGpa、io_redirect_*、io_robPendingPtr_* 与"
        "后续重发/重查"
    ),
)


# ---------------------------------------------------------------------------
# COV-GPA / FC-GPADDR / CK-GPADDR：客户物理地址计算
# ---------------------------------------------------------------------------

GPADDR = CoverGroupDef(
    "tlb2.gpaddr",
    (
        CoverPointDef(
            "gpaddr_lane",
            {
                "lane0": Bin.values("lane0"),
                "lane1": Bin.values("lane1"),
            },
            description="[CK-GPADDR] DUT 实测：有效响应所属路号",
        ),
        CoverPointDef(
            "gpaddr_source",
            {
                "precheck_fault_processed_fullva": Bin.values(
                    "precheck_fault_processed_fullva"
                ),
                "precheck_fault_instr_low51_zero_ext": Bin.values(
                    "precheck_fault_instr_low51_zero_ext"
                ),
                "s2_only_cross_page_fix": Bin.values(
                    "s2_only_cross_page_fix"
                ),
                "s2_only_cross_page_fallback_zero_ext": Bin.values(
                    "s2_only_cross_page_fallback_zero_ext"
                ),
                "hit_leaf_offset": Bin.values("hit_leaf_offset"),
                "hit_nonleaf_index_x8": Bin.values("hit_nonleaf_index_x8"),
                "no_gpa_needed": Bin.values("no_gpa_needed"),
            },
            description=(
                "[CK-GPADDR] 独立 GPA 模型分类：地址来源与计算路径"
                "（预检故障处理完整地址/指令低51位零扩展/仅二级跨页修正与"
                "回退/叶偏移/非叶索引乘8/无需 GPA）"
            ),
        ),
        CoverPointDef(
            "gpaddr_cmd",
            {
                "load": Bin.values("load"),
                "store": Bin.values("store"),
                "inst": Bin.values("inst"),
            },
            description="[CK-GPADDR] 实际激励分类：GPA 对应命令类别",
        ),
    ),
    description=(
        "COV-GPA / FC-GPADDR / CK-GPADDR：客户物理地址计算；采样入口 "
        "TLB2CoverageModel.sample_gpaddr，逐有效响应路观察 gpaddr_0 与 "
        "miss/异常位"
    ),
)


# ---------------------------------------------------------------------------
# 定义、采样元数据与可追溯登记
# ---------------------------------------------------------------------------

TRANSACTION_GROUPS = {
    "tlb2.pipe_entry": PIPE_ENTRY,
    "tlb2.pipe_response": PIPE_RESPONSE,
    "tlb2.reset": RESET,
    "tlb2.addr": ADDR,
    "tlb2.precheck": PRECHECK,
    "tlb2.match": MATCH,
    "tlb2.perm": PERM,
    "tlb2.refill_walk": REFILL_WALK,
    "tlb2.refill_write": REFILL_WRITE,
    "tlb2.refill_retry": REFILL_RETRY,
    "tlb2.gpa": GPA,
    "tlb2.gpaddr": GPADDR,
}

SIGNAL_GROUPS = {
    "tlb2.perf": PERF,
}

DEFINITIONS = {**TRANSACTION_GROUPS, **SIGNAL_GROUPS}

PLANNED_CHECKPOINTS = (
    "CK-INPUT",
    "CK-ALIGN",
    "CK-RESET",
    "CK-PERF",
    "CK-SELECT",
    "CK-PRECHECK",
    "CK-MATCH",
    "CK-PERM",
    "CK-REFILL",
    "CK-GPA",
    "CK-GPADDR",
)

GAP_CHECKPOINTS = ("CK-FENCE", "CK-REDIRECT", "CK-ENV")

CK_TO_GROUPS = {
    "CK-INPUT": ("tlb2.pipe_entry",),
    "CK-ALIGN": ("tlb2.pipe_response",),
    "CK-RESET": ("tlb2.reset",),
    "CK-PERF": ("tlb2.perf",),
    "CK-SELECT": ("tlb2.addr",),
    "CK-PRECHECK": ("tlb2.precheck",),
    "CK-MATCH": ("tlb2.match",),
    "CK-PERM": ("tlb2.perm",),
    "CK-REFILL": (
        "tlb2.refill_walk",
        "tlb2.refill_write",
        "tlb2.refill_retry",
    ),
    "CK-GPA": ("tlb2.gpa",),
    "CK-GPADDR": ("tlb2.gpaddr",),
}

SAMPLING = {
    "tlb2.pipe_entry": {
        "requirement": "FC-PIPE",
        "coverage": "COV-PIPE",
        "checkpoints": ("CK-INPUT",),
        "backend": "transaction",
        "entry": "TLB2CoverageModel.sample_pipe_entry",
        "phase": "入口拍（非复位上升沿，预热两拍后）",
        "observes": (
            "io_requestor_0/1_req_valid, req_bits_cmd, "
            "req_bits_fromHwPrefetch, req_bits_hyperinst"
        ),
    },
    "tlb2.pipe_response": {
        "requirement": "FC-PIPE",
        "coverage": "COV-PIPE",
        "checkpoints": ("CK-ALIGN",),
        "backend": "transaction",
        "entry": "TLB2CoverageModel.sample_pipe_response",
        "phase": "响应拍（入口后第 n+1 上升沿，逐拍含空泡）",
        "observes": (
            "io_requestor_0/1_resp_valid, io_pmp_0/1_valid, "
            "io_pmpMode_0/1, io_requestor_0/1_req_kill 与上一拍请求上下文"
        ),
    },
    "tlb2.reset": {
        "requirement": "FC-RESET",
        "coverage": "COV-PIPE",
        "checkpoints": ("CK-RESET",),
        "backend": "transaction",
        "entry": "TLB2CoverageModel.sample_reset",
        "phase": "复位有效期间与释放后的上升沿",
        "observes": (
            "reset, io_requestor_0/1_resp_valid, io_pmp_0/1_valid, "
            "io_ptw_req_0/1_valid 与预热后首笔响应"
        ),
    },
    "tlb2.perf": {
        "requirement": "FC-PERF",
        "coverage": "COV-PIPE",
        "checkpoints": ("CK-PERF",),
        "backend": "signal",
        "entry": "bind_perf_group(dut) -> Execution(backend, coverage=[...])",
        "phase": "RisingEdge(dut.clock) 连续采样（两拍延迟后输出值）",
        "observes": "io_perf_0_value, io_perf_1_value",
    },
    "tlb2.addr": {
        "requirement": "FC-ADDR",
        "coverage": "COV-ADDR",
        "checkpoints": ("CK-SELECT",),
        "backend": "transaction",
        "entry": "TLB2CoverageModel.sample_addr",
        "phase": "有效响应拍（入口后第 n+1 上升沿，逐路）",
        "observes": (
            "io_requestor_0/1_resp_bits_paddr_0, resp_bits_fullva, "
            "resp_bits_pbmt_0, resp_bits_miss, resp_bits_excp_0_vaNeedExt "
            "与延迟配置"
        ),
    },
    "tlb2.precheck": {
        "requirement": "FC-PRECHECK",
        "coverage": "COV-ADDR",
        "checkpoints": ("CK-PRECHECK",),
        "backend": "transaction",
        "entry": "TLB2CoverageModel.sample_precheck",
        "phase": "有效响应拍（入口后第 n+1 上升沿，逐路）",
        "observes": (
            "req_bits_checkfullva, req_bits_fullva, resp_bits_excp_0_pf_ld/st, "
            "gpf_ld/st, af_ld/st, resp_bits_miss, isForVSnonLeafPTE, "
            "excp_0_vaNeedExt"
        ),
    },
    "tlb2.match": {
        "requirement": "FC-MATCH",
        "coverage": "COV-ADDR",
        "checkpoints": ("CK-MATCH",),
        "backend": "transaction",
        "entry": "TLB2CoverageModel.sample_match",
        "phase": "有效响应拍与同拍/前一拍 Return 广播历史",
        "observes": (
            "io_ptw_resp_valid 与 s1/s2 广播负载历史, resp_bits_paddr_0, "
            "resp_bits_pbmt_0, resp_bits_miss/异常位"
        ),
    },
    "tlb2.perm": {
        "requirement": "FC-PERM",
        "coverage": "COV-ADDR",
        "checkpoints": ("CK-PERM",),
        "backend": "transaction",
        "entry": "TLB2CoverageModel.sample_perm",
        "phase": "有效响应拍（入口后第 n+1 上升沿，逐路）",
        "observes": (
            "resp_bits_excp_0_gpf_ld/st, pf_ld/st, af_ld/st, resp_bits_pbmt_0, "
            "resp_bits_isForVSnonLeafPTE 与延迟权限配置"
        ),
    },
    "tlb2.refill_walk": {
        "requirement": "FC-REFILL",
        "coverage": "COV-RETRY",
        "checkpoints": ("CK-REFILL",),
        "backend": "transaction",
        "entry": "TLB2CoverageModel.sample_refill_walk",
        "phase": "与对应 Reply 同拍的响应拍（逐路）",
        "observes": (
            "io_ptw_req_0/1_valid, ptw_req_0/1_bits_vpn, s2xlate, getGpa, "
            "fromHwPrefetch 与内部缺失/取消/匹配/占用状态"
        ),
    },
    "tlb2.refill_write": {
        "requirement": "FC-REFILL",
        "coverage": "COV-RETRY",
        "checkpoints": ("CK-REFILL",),
        "backend": "transaction",
        "entry": "TLB2CoverageModel.sample_refill_write",
        "phase": "每个非复位上升沿（写使能作用拍与延迟 Fence 生效拍）",
        "observes": (
            "io_ptw_resp_valid 与广播负载, 延迟 Fence, "
            "io_csr_*_changed/virtChanged 与后续重查结果"
        ),
    },
    "tlb2.refill_retry": {
        "requirement": "FC-REFILL",
        "coverage": "COV-RETRY",
        "checkpoints": ("CK-REFILL",),
        "backend": "transaction",
        "entry": "TLB2CoverageModel.sample_refill_retry",
        "phase": "广播回填或延迟失效后的重查响应拍（逐路）",
        "observes": "重查请求响应 paddr_0/pbmt_0/miss 与已知表项历史",
    },
    "tlb2.gpa": {
        "requirement": "FC-GPA",
        "coverage": "COV-GPA",
        "checkpoints": ("CK-GPA",),
        "backend": "transaction",
        "entry": "TLB2CoverageModel.sample_gpa",
        "phase": "响应拍与 GPA 占用/释放/重试事件拍",
        "observes": (
            "io_ptw_req_0/1_valid/getGpa, resp_bits_miss/异常位, "
            "io_redirect_*, io_robPendingPtr_* 与后续重发/重查"
        ),
    },
    "tlb2.gpaddr": {
        "requirement": "FC-GPADDR",
        "coverage": "COV-GPA",
        "checkpoints": ("CK-GPADDR",),
        "backend": "transaction",
        "entry": "TLB2CoverageModel.sample_gpaddr",
        "phase": "有效响应拍（入口后第 n+1 上升沿，逐路）",
        "observes": "io_requestor_0/1_resp_bits_gpaddr_0 与 miss/异常位",
    },
}


def validate_traceability():
    """检查覆盖模型与已确认且含 planned 单元的 CK 账目一致。"""
    missing = [ck for ck in PLANNED_CHECKPOINTS if ck not in CK_TO_GROUPS]
    assert not missing, f"planned CK missing coverage mapping: {missing}"
    for ck, group_names in CK_TO_GROUPS.items():
        for group_name in group_names:
            assert group_name in DEFINITIONS, (
                f"{ck} references undefined coverage group {group_name}"
            )
    for ck in GAP_CHECKPOINTS:
        assert ck not in CK_TO_GROUPS, (
            f"gap/deferred checkpoint {ck} must not have formal target"
        )
    for name in DEFINITIONS:
        assert name in SAMPLING, f"coverage group {name} missing sampling metadata"
    return True


def perf_execution(backend, dut, *, clock=None, capture=True):
    """绑定 tlb2.perf 到真实 perf 输出并登记到 Execution，返回该 Execution。"""
    group = PERF.instantiate("tlb2.perf", capture=capture)
    group.bind(
        trigger=RisingEdge(dut.clock if clock is None else clock),
        fields={
            "perf_trans": dut.io_perf_0_value,
            "perf_walk": dut.io_perf_1_value,
        },
        strategy="auto",
    )
    return Execution(backend, coverage=[group])


def bind_perf_group(dut, *, clock=None, capture=True):
    """绑定 tlb2.perf 到真实 perf 输出，返回可加入 Execution 的组实例。"""
    group = PERF.instantiate("tlb2.perf", capture=capture)
    group.bind(
        trigger=RisingEdge(dut.clock if clock is None else clock),
        fields={
            "perf_trans": dut.io_perf_0_value,
            "perf_walk": dut.io_perf_1_value,
        },
        strategy="auto",
    )
    return group


class TLB2CoverageModel:
    """事务快照覆盖组实例集合与各采样入口。

    环境在 Monitor 的唯一消费路径调用对应 sample_* 方法；不直接
    sample() 物理引脚，也不在两条路径重复统计同一观察。
    """

    def __init__(self, *, capture=True):
        self.capture = capture
        self.pipe_entry = PIPE_ENTRY.instantiate(
            "tlb2.pipe_entry", capture=capture
        )
        self.pipe_response = PIPE_RESPONSE.instantiate(
            "tlb2.pipe_response", capture=capture
        )
        self.reset = RESET.instantiate("tlb2.reset", capture=capture)
        self.addr = ADDR.instantiate("tlb2.addr", capture=capture)
        self.precheck = PRECHECK.instantiate(
            "tlb2.precheck", capture=capture
        )
        self.match = MATCH.instantiate("tlb2.match", capture=capture)
        self.perm = PERM.instantiate("tlb2.perm", capture=capture)
        self.refill_walk = REFILL_WALK.instantiate(
            "tlb2.refill_walk", capture=capture
        )
        self.refill_write = REFILL_WRITE.instantiate(
            "tlb2.refill_write", capture=capture
        )
        self.refill_retry = REFILL_RETRY.instantiate(
            "tlb2.refill_retry", capture=capture
        )
        self.gpa = GPA.instantiate("tlb2.gpa", capture=capture)
        self.gpaddr = GPADDR.instantiate("tlb2.gpaddr", capture=capture)
        self.groups = {
            "tlb2.pipe_entry": self.pipe_entry,
            "tlb2.pipe_response": self.pipe_response,
            "tlb2.reset": self.reset,
            "tlb2.addr": self.addr,
            "tlb2.precheck": self.precheck,
            "tlb2.match": self.match,
            "tlb2.perm": self.perm,
            "tlb2.refill_walk": self.refill_walk,
            "tlb2.refill_write": self.refill_write,
            "tlb2.refill_retry": self.refill_retry,
            "tlb2.gpa": self.gpa,
            "tlb2.gpaddr": self.gpaddr,
        }

    def sample_pipe_entry(self, *, req_valid_0, req_valid_1, cmd0=0, cmd1=0,
                          from_hw_prefetch0=0, from_hw_prefetch1=0,
                          hyperinst0=0, hyperinst1=0):
        v0 = 1 if req_valid_0 else 0
        v1 = 1 if req_valid_1 else 0
        self.pipe_entry.sample({
            "req_valid_0": v0,
            "req_valid_1": v1,
            "req_lane": classify_lane_mask(v0, v1),
            "access_class": classify_access_class(
                v0, v1, from_hw_prefetch0, from_hw_prefetch1,
                hyperinst0, hyperinst1,
            ),
            "cmd_class_lane0": classify_cmd(cmd0),
            "cmd_class_lane1": classify_cmd(cmd1),
        })

    def sample_pipe_response(self, *, resp_valid_0, resp_valid_1,
                             pmp_valid_0, pmp_valid_1,
                             pmp_mode_0=0, pmp_mode_1=0, kill_any=0,
                             prev_req_valid_0=0, prev_req_valid_1=0,
                             prev_from_hw_prefetch0=0,
                             prev_from_hw_prefetch1=0,
                             prev_hyperinst0=0, prev_hyperinst1=0):
        r0 = 1 if resp_valid_0 else 0
        r1 = 1 if resp_valid_1 else 0
        p0 = 1 if pmp_valid_0 else 0
        p1 = 1 if pmp_valid_1 else 0
        self.pipe_response.sample({
            "resp_lane": classify_lane_mask(r0, r1),
            "pmp_lane": classify_lane_mask(p0, p1),
            "pmp_valid_0": p0,
            "pmp_valid_1": p1,
            "pmp_mode_0": int(pmp_mode_0) & 0x3,
            "pmp_mode_1": int(pmp_mode_1) & 0x3,
            "kill_on_response": 1 if (kill_any and (r0 or r1)) else 0,
            "resp_access_class": classify_access_class(
                prev_req_valid_0, prev_req_valid_1,
                prev_from_hw_prefetch0, prev_from_hw_prefetch1,
                prev_hyperinst0, prev_hyperinst1,
            ),
        })

    def sample_reset(self, *, in_flight, outcome):
        phase = "inflight" if in_flight else "idle"
        self.reset.sample({
            "reset_phase": phase,
            "reset_outcome": outcome,
        })

    def sample_addr(self, *, lane, source, translate_mode, cmd, pmm_sel,
                    fullva_ext):
        self.addr.sample({
            "addr_lane": lane,
            "addr_source": source,
            "translate_mode": translate_mode,
            "cmd_class": cmd,
            "pmm_sel": pmm_sel,
            "fullva_ext": fullva_ext,
        })

    def sample_precheck(self, *, lane, check_enabled, cmd, fault,
                        public_class, suppressed=False):
        if fault == "none":
            suppress = "no_precheck_fault"
        elif suppressed:
            suppress = "fault_public_suppressed"
        else:
            suppress = "unmatched_violation"
        self.precheck.sample({
            "precheck_lane": lane,
            "check_state": "enabled" if check_enabled else "disabled",
            "precheck_cmd": cmd,
            "precheck_fault": fault,
            "precheck_public": public_class,
            "precheck_suppress": suppress,
        })

    def sample_match(self, *, lane, match_result, write_state,
                     priority_result):
        self.match.sample({
            "match_lane": lane,
            "match_result": match_result,
            "write_only_state": write_state,
            "priority_result": priority_result,
        })

    def sample_perm(self, *, lane, cmd, result_public, cause, priority,
                    pbmt, pbmt_path, nonleaf):
        self.perm.sample({
            "perm_lane": lane,
            "perm_cmd": cmd,
            "perm_result": result_public,
            "perm_cause": cause,
            "perm_priority": priority,
            "perm_pbmt": int(pbmt) & 0x3,
            "perm_pbmt_path": pbmt_path,
            "nonleaf_state": nonleaf,
        })

    def sample_refill_walk(self, *, lane, issue, walk_valid,
                           walk_getgpa=0, walk_prefetch=0, walk_s2xlate=0):
        self.refill_walk.sample({
            "walk_lane": lane,
            "walk_issue": issue,
            "walk_valid": 1 if walk_valid else 0,
            "walk_getgpa": int(walk_getgpa) & 0x1,
            "walk_prefetch": int(walk_prefetch) & 0x1,
            "walk_s2xlate": int(walk_s2xlate) & 0x3,
        })

    def sample_refill_write(self, *, return_valid, fence_delayed,
                            write_state):
        self.refill_write.sample({
            "return_valid": "present" if return_valid else "absent",
            "fence_delayed": "present" if fence_delayed else "absent",
            "write_state": write_state,
        })

    def sample_refill_retry(self, *, lane, outcome):
        self.refill_retry.sample({
            "retry_lane": lane,
            "retry_outcome": outcome,
        })

    def sample_gpa(self, *, lane, getflag, occupy, rob_state,
                   redirect_state):
        self.gpa.sample({
            "gpa_lane": lane,
            "gpa_getflag": getflag,
            "gpa_occupy": occupy,
            "rob_state": rob_state,
            "redirect_state": redirect_state,
        })

    def sample_gpaddr(self, *, lane, source, cmd):
        self.gpaddr.sample({
            "gpaddr_lane": lane,
            "gpaddr_source": source,
            "gpaddr_cmd": cmd,
        })
