"""Functional coverage model for TLB_1.

The groups below follow the design/verification specifications:
``ut_project/docs/spec/design/TLB_1.md`` (FG/FC/CK) and
``ut_project/docs/spec/verification/TLB_1.md`` (behavior matrix).

Formal coverage groups (capture=True by default) are sampled once per real
DUT observation from the monitor/transaction consumption path.  Every
coverpoint/cross description starts with its ``[CK-...]`` association so the
checkpoint <-> coverage mapping stays traceable.

Group -> requirement / observation summary:
  COV-PIPE : FC-PIPE-VALID  (FG-API)
             io_requestor_0..3_req_valid / req_bits_kill / req_kill,
             io_requestor_0..3_resp_valid and the async reset edge.
  COV-MAP  : FC-MAP-ADDR, FC-MAP-EXCP (FG-CORE)
             io_requestor_0..3_resp_bits_paddr_0/paddr_1/gpaddr_0/fullva/
             pbmt_0/miss/fastMiss/excp_0_* and delayed Context mode/privilege.
  COV-FILL : FC-FILL-WRITE (FG-RECOVERY)
             io_ptw_resp_valid write gating, delayed io_sfence_* fence,
             Context change flags, and re-query hit/miss after bypass is idle.
  COV-WALK : FC-WALK-ISSUE (FG-RECOVERY)
             io_ptw_req_0..3_valid/bits_vpn/bits_s2xlate/bits_getGpa/
             bits_fromHwPrefetch, io_tlbreplay_0..3, io_redirect_* and
             io_robPendingPtr_*.
  COV-SIDE : FC-PIPE-PROTECT, FC-PIPE-COUNT (FG-API)
             io_pmp_0..3_valid/bits_addr/bits_cmd, io_pmpMode_0..3,
             io_requestor_*_req_bits_pmp_addr/no_translate and
             io_perf_0_value/io_perf_1_value.

CK-PADDR / FC-MAP-PADDR / S-PADDR-DUAL stay ``inferred``/``gap`` (no
independent contract for paddr_0/paddr_1 or the Protect address source), so
no formal bins are claimed for them yet.
"""

from toffee import Bin, CoverGroupDef, CoverPointDef, CrossDef

__all__ = [
    "COV_PIPE_DEF",
    "COV_MAP_DEF",
    "COV_FILL_DEF",
    "COV_WALK_DEF",
    "COV_SIDE_DEF",
    "COVERAGE_DEFINITIONS",
    "GROUP_REQUIREMENTS",
    "CK_SAMPLING_CONTRACT",
    "CoverageModel",
]


COV_PIPE_DEF = CoverGroupDef(
    "COV-PIPE",
    (
        CoverPointDef(
            "lane",
            {
                "lane0": Bin.values(0),
                "lane1": Bin.values(1),
                "lane2": Bin.values(2),
                "lane3": Bin.values(3),
            },
            description="[CK-VALID] 路号采样，覆盖四路独立响应（路3为精简通道）",
        ),
        CoverPointDef(
            "startup_phase",
            {
                "window": Bin.values(0),
                "satisfied": Bin.values(1),
            },
            description="[CK-ENV] 启动前置窗口（两拍空请求、零直通、无返回/栅栏、Context稳定）与满足状态",
        ),
        CoverPointDef(
            "issue_count",
            {
                "idle": Bin.values(0),
                "single": Bin.values(1),
                "two": Bin.values(2),
                "three": Bin.values(3),
                "four": Bin.values(4),
            },
            description="[CK-VALID] n拍有效且未随包取消的请求路数（空/单路/部分/四路）",
        ),
        CoverPointDef(
            "lane_continuity",
            {
                "idle": Bin.values(0),
                "isolated": Bin.values(1),
                "continuous": Bin.values(2),
            },
            description="[CK-VALID] 单路空拍、孤立有效与连续有效请求",
        ),
        CoverPointDef(
            "cancel_kind",
            {
                "none": Bin.values(0),
                "bundle_kill": Bin.values(1),
                "late_kill": Bin.values(2),
                "combo": Bin.values(3),
            },
            description="[CK-VALID] 无取消、随包取消、晚取消（路0..2）及二者组合",
        ),
        CoverPointDef(
            "reset_event",
            {
                "none": Bin.values(0),
                "async_clear": Bin.values(1),
                "reset_priority": Bin.values(2),
                "recover": Bin.values(3),
            },
            description="[CK-VALID] 异步复位立即清资格、复位与采样同沿优先、释放后恢复",
        ),
        CoverPointDef(
            "resp_valid",
            {
                "invalid": Bin.values(0),
                "valid": Bin.values(1),
            },
            description="[CK-VALID] n+1拍各路响应资格（valid）",
        ),
    ),
    (
        CrossDef(
            "lane_x_continuity",
            ("lane", "lane_continuity"),
            description="[CK-VALID] 路号与空拍/孤立/连续请求交叉",
        ),
    ),
    description=(
        "COV-PIPE：对应 FC-PIPE-VALID (FG-API)；观察 "
        "io_requestor_0..3_req_valid/req_bits_kill/req_kill、"
        "io_requestor_0..3_resp_valid 与复位沿；采样于每拍每路入口/响应观察点。"
        "有效采样条件：自复位释放的启动窗口起每拍逐路采样（含异步复位断言、"
        "复位与采样同沿、释放恢复拍）；比较位置：CK-ENV 启动前置监视器与 "
        "CK-VALID 的 M-ENV-STARTUP/M-VALID-* 独立资格比较。"
    ),
)


COV_MAP_DEF = CoverGroupDef(
    "COV-MAP",
    (
        CoverPointDef(
            "lane",
            {
                "lane0": Bin.values(0),
                "lane1": Bin.values(1),
                "lane2": Bin.values(2),
                "lane3": Bin.values(3),
            },
            description="[CK-ADDR, CK-EXCP] 有效响应路号（路0..3，路3为精简结果通道）",
        ),
        CoverPointDef(
            "priv",
            {
                "u": Bin.values(0),
                "s": Bin.values(1),
            },
            description="[CK-ADDR, CK-EXCP] 有效特权类别 U/S（含虚拟化上下文）",
        ),
        CoverPointDef(
            "xlate_mode",
            {
                "off": Bin.values(0),
                "normal": Bin.values(1),
                "only_s1": Bin.values(2),
                "only_s2": Bin.values(3),
                "two_stage": Bin.values(4),
            },
            description="[CK-ADDR] 翻译模式：关闭/普通/仅一级/仅二级/双级",
        ),
        CoverPointDef(
            "addr_kind",
            {
                "direct": Bin.values(0),
                "table_hit": Bin.values(1),
                "bypass_hit": Bin.values(2),
                "table_and_bypass": Bin.values(3),
                "miss": Bin.values(4),
            },
            description="[CK-ADDR] 地址来源：直出/表命中/旁路命中/表与旁路同时命中/失配",
        ),
        CoverPointDef(
            "excp_kind",
            {
                "none": Bin.values(0),
                "pf": Bin.values(1),
                "gpf": Bin.values(2),
                "af": Bin.values(3),
            },
            description="[CK-EXCP] 有效响应公开异常种类（无/PF/GPF/AF）",
        ),
        CoverPointDef(
            "precheck_case",
            {
                "ok": Bin.values(0),
                "pf_bound": Bin.values(1),
                "gpf_bound": Bin.values(2),
                "af_bound": Bin.values(3),
                "disabled": Bin.values(4),
            },
            description=(
                "[CK-EXCP] 完整地址预检：边界内/一级39或48位PF/"
                "仅二级41或50位GPF/未翻译48位AF/checkfullva关闭"
            ),
        ),
        CoverPointDef(
            "perm_case",
            {
                "allowed": Bin.values(0),
                "cmd_denied": Bin.values(1),
                "priv_denied": Bin.values(2),
                "sum_mxr_denied": Bin.values(3),
                "hlvx_denied": Bin.values(4),
                "ad_missing": Bin.values(5),
            },
            description=(
                "[CK-EXCP] 权限与A/D判定：允许/命令权限拒绝/特权拒绝/"
                "SUM-MXR拒绝/HLVX拒绝/A或D位缺失"
            ),
        ),
        CoverPointDef(
            "priority_case",
            {
                "none": Bin.values(0),
                "af_over_pf": Bin.values(1),
                "pf_over_gpf": Bin.values(2),
                "precheck_masks_miss": Bin.values(3),
            },
            description=(
                "[CK-EXCP] 异常优先级与屏蔽：无/AF抑制页故障/"
                "一级有效PF抑制GPF/预检故障屏蔽公开miss"
            ),
        ),
        CoverPointDef(
            "fast_miss",
            {
                "no": Bin.values(0),
                "yes": Bin.values(1),
            },
            description="[CK-EXCP] fastMiss：翻译开启且表与旁路两源均未命中",
        ),
        CoverPointDef(
            "internal_cause",
            {
                "none": Bin.values(0),
                "table_miss": Bin.values(1),
                "gpa_fault": Bin.values(2),
            },
            description="[CK-EXCP] 内部miss原因：无/翻译未命中/客体页故障附加原因",
        ),
        CoverPointDef(
            "gpa_exclude",
            {
                "not_applicable": Bin.values(0),
                "only_s2": Bin.values(1),
                "hw_prefetch": Bin.values(2),
                "matched_result": Bin.values(3),
                "bypass": Bin.values(4),
                "redirect": Bin.values(5),
            },
            description=(
                "[CK-EXCP] 客体页故障附加内部miss的排除条件："
                "仅二级/硬件预取/匹配补取结果/旁路/相应前拍重定向"
            ),
        ),
    ),
    (
        CrossDef(
            "mode_x_priv",
            ("xlate_mode", "priv"),
            include=(
                ("off", "u"),
                ("off", "s"),
                ("normal", "u"),
                ("normal", "s"),
                ("only_s1", "u"),
                ("only_s1", "s"),
                ("only_s2", "u"),
                ("only_s2", "s"),
                ("two_stage", "u"),
                ("two_stage", "s"),
            ),
            description="[CK-ADDR] 翻译模式与特权交叉（关闭/普通/仅一级/仅二级/双级 × U/S）",
        ),
    ),
    description=(
        "COV-MAP：对应 FC-MAP-ADDR、FC-MAP-EXCP (FG-CORE)；观察 "
        "io_requestor_0..3_resp_bits_paddr_0/paddr_1/gpaddr_0/fullva/pbmt_0/"
        "miss/fastMiss/excp_0_* 与两级延迟后的 Context 模式/特权；"
        "采样于有效响应拍每路 Result。"
        "有效采样条件：仅在该路 n+1 拍 resp_valid=1 时采样（路3 仅取公开字段）；"
        "比较位置：CK-ADDR 的 M-ADDR-* 地址/偏移/PBMT/模式比较与 CK-EXCP 的 "
        "M-EXCP-* 预检/权限/优先级/miss/fastMiss 比较。"
    ),
)


COV_FILL_DEF = CoverGroupDef(
    "COV-FILL",
    (
        CoverPointDef(
            "table_level",
            {
                "empty": Bin.values(0),
                "partial": Bin.values(1),
                "full": Bin.values(2),
            },
            description="[CK-WRITE] 表占用：空表/部分/48项满表",
        ),
        CoverPointDef(
            "write_gate",
            {
                "written": Bin.values(0),
                "blocked_change": Bin.values(1),
                "blocked_fence": Bin.values(2),
                "blocked_occupancy": Bin.values(3),
                "blocked_new_need": Bin.values(4),
                "blocked_gpa_return": Bin.values(5),
            },
            description=(
                "[CK-WRITE] 写入门控：允许写/变化标记阻断/延迟栅栏阻断/"
                "共享补取占用阻断/新补取需求阻断/补取返回阻断"
            ),
        ),
        CoverPointDef(
            "return_fence_overlap",
            {
                "none": Bin.values(0),
                "overlapped": Bin.values(1),
            },
            description="[CK-WRITE] 有效返回与延迟栅栏在生效拍重叠",
        ),
        CoverPointDef(
            "noqueue_check",
            {
                "not_applicable": Bin.values(0),
                "no_late_write": Bin.values(1),
            },
            description="[CK-WRITE] 被禁写返回不排队，解除阻断后不补写",
        ),
        CoverPointDef(
            "keep_existing",
            {
                "not_applicable": Bin.values(0),
                "existing_kept": Bin.values(1),
            },
            description="[CK-WRITE] 变化标记阻断回填只阻止写入、不清空已有有效项",
        ),
        CoverPointDef(
            "replace_kind",
            {
                "none": Bin.values(0),
                "first_fill": Bin.values(1),
                "replacement": Bin.values(2),
                "touch_update": Bin.values(3),
            },
            description="[CK-WRITE] 替换历史：空表首填/满表按索引替换/查询触碰更新历史",
        ),
        CoverPointDef(
            "fence_category",
            {
                "none": Bin.values(0),
                "normal": Bin.values(1),
                "virtual": Bin.values(2),
                "gpa": Bin.values(3),
                "gpa_over_virtual": Bin.values(4),
            },
            description="[CK-WRITE] 栅栏类别与优先级：无/普通/虚拟/客体物理/客体物理优先于虚拟",
        ),
        CoverPointDef(
            "fence_scope",
            {
                "not_applicable": Bin.values(0),
                "matched": Bin.values(1),
                "not_matched": Bin.values(2),
                "asid_global_protected": Bin.values(3),
                "gpa_rs2_set": Bin.values(4),
                "gpa_rs2_clear": Bin.values(5),
            },
            description=(
                "[CK-WRITE] 栅栏范围与ASID/GPA规则：命中/不命中/"
                "ASID分支保护全局项/客体物理第二范围位1清有二级翻译项/否则比较标识"
            ),
        ),
        CoverPointDef(
            "mask_case",
            {
                "not_applicable": Bin.values(0),
                "multihit_forced_clear": Bin.values(1),
                "normal_clear_mask": Bin.values(2),
                "write_selected_no_clear": Bin.values(3),
            },
            description=(
                "[CK-WRITE] 有效位清除掩码：多命中强制清除/"
                "未选写时普通清除掩码清除/选中写时普通掩码不清除"
            ),
        ),
        CoverPointDef(
            "reset_event",
            {
                "none": Bin.values(0),
                "valid_cleared": Bin.values(1),
                "history_cleared": Bin.values(2),
            },
            description="[CK-WRITE] 复位异步清48个有效位并将替换历史置零",
        ),
    ),
    description=(
        "COV-FILL：对应 FC-FILL-WRITE (FG-RECOVERY)；观察 io_ptw_resp_valid "
        "写入门控、延迟 io_sfence_* 栅栏、Context 变化标记，以及隔开旁路后"
        "重查的 miss/excp/paddr；采样于返回沿及后续重查观察点。"
        "有效采样条件：仅在该拍存在有效 Return 写入尝试、有效延迟栅栏/复位事件，"
        "或旁路已隔离后的重查观察拍采样（空闲拍不记写入门控/替换/栅栏命中）；"
        "比较位置：CK-WRITE 的 M-WRITE-* 影子表与替换/栅栏范围独立模型比较。"
    ),
)


COV_WALK_DEF = CoverGroupDef(
    "COV-WALK",
    (
        CoverPointDef(
            "lane",
            {
                "lane0": Bin.values(0),
                "lane1": Bin.values(1),
                "lane2": Bin.values(2),
                "lane3": Bin.values(3),
            },
            description="[CK-WALK, CK-CONFLICT] 候选/冲突路号（路0..3）",
        ),
        CoverPointDef(
            "dispatch",
            {
                "idle": Bin.values(0),
                "walk": Bin.values(1),
                "retry": Bin.values(2),
            },
            description="[CK-WALK] 同路Walk/Retry互斥分流：无候选无晚取消/发Walk/重放Retry",
        ),
        CoverPointDef(
            "candidate_cause",
            {
                "none": Bin.values(0),
                "table_miss": Bin.values(1),
                "gpa_fault": Bin.values(2),
            },
            description="[CK-WALK] 内部miss候选原因：无/翻译未命中/客体页故障附加原因",
        ),
        CoverPointDef(
            "block_reason",
            {
                "none": Bin.values(0),
                "matched_return_current": Bin.ignore(Bin.values(1)),
                "matched_return_prev": Bin.ignore(Bin.values(2)),
                "retry_needed": Bin.values(3),
                "shared_conflict": Bin.values(4),
                "late_kill": Bin.values(5),
            },
            description=(
                "[CK-WALK] 阻塞原因：无/需重试补取/共享补取异页或异类型"
                "冲突/晚取消。当前匹配返回与前拍匹配返回与旁路命中同源，"
                "合法刺激下命中即消除候选，无法与 Retry 候选同拍成立，"
                "故按 RTL 与 P-WALK 独立依据标为 ignore（不计入分母）。"
            ),
        ),
        CoverPointDef(
            "late_kill_case",
            {
                "none": Bin.values(0),
                "retry_on_late_kill": Bin.values(1),
                "lane3_no_late_kill_path": Bin.values(2),
            },
            description=(
                "[CK-WALK] 晚取消：路0..2命中前拍valid置Retry并抑制Walk；"
                "路3无独立晚取消路径"
            ),
        ),
        CoverPointDef(
            "gpa_eligibility",
            {
                "not_applicable": Bin.values(0),
                "rob_match": Bin.values(1),
                "cmd_low2_eq2": Bin.values(2),
                "mabuf_lane3": Bin.values(3),
                "ineligible_blocked": Bin.values(4),
            },
            description=(
                "[CK-WALK] GPA补取资格：ROB三元组相同/命令低两位=2/"
                "路3来自MABUF/不满足时阻塞并置Retry"
            ),
        ),
        CoverPointDef(
            "shared_relation",
            {
                "not_applicable": Bin.values(0),
                "same_page_same_type": Bin.values(1),
                "other_page": Bin.values(2),
                "other_type": Bin.values(3),
            },
            description="[CK-WALK, CK-CONFLICT] 共享补取占用关系：无/同页同类型/异页/异类型",
        ),
        CoverPointDef(
            "gpa_cause",
            {
                "normal_miss": Bin.values(0),
                "gpa_fault": Bin.values(1),
            },
            description="[CK-WALK, CK-CONFLICT] 候选类型：普通未命中/客体页故障补取",
        ),
        CoverPointDef(
            "shared_cleanup",
            {
                "none": Bin.values(0),
                "matched_fill_used": Bin.values(1),
                "redirect_cleared": Bin.values(2),
                "multihit_cleared": Bin.values(3),
                "bypass_cleared": Bin.values(4),
                "counter_full_cleared": Bin.values(5),
                "reset_cleared": Bin.values(6),
                "nonmatching_kept": Bin.values(7),
                "counter_incremented": Bin.values(8),
            },
            description=(
                "[CK-WALK] 共享GPA记录清理与计数：匹配补取使用/适用重定向/"
                "多命中/旁路清理/9位计数满/复位/非匹配保留/占用时有效返回递增"
            ),
        ),
        CoverPointDef(
            "public_miss_masked",
            {
                "no": Bin.values(0),
                "yes": Bin.values(1),
            },
            description="[CK-WALK] 预检故障屏蔽公开miss但内部候选仍独立判断",
        ),
        CoverPointDef(
            "conflict_kind",
            {
                "none": Bin.values(0),
                "other_page": Bin.values(1),
                "other_type": Bin.values(2),
            },
            description="[CK-CONFLICT] 共享补取占用期间无晚取消的异页/异类型候选：Retry高且Walk低",
        ),
        CoverPointDef(
            "walk_s2xlate",
            {
                "not_applicable": Bin.values(0),
                "normal": Bin.values(1),
                "only_s1": Bin.values(2),
                "only_s2": Bin.values(3),
                "two_stage": Bin.values(4),
            },
            description="[CK-WALK] Walk载荷s2xlate编码：普通0/仅一级1/仅二级2/双级3",
        ),
        CoverPointDef(
            "walk_get_gpa",
            {
                "not_applicable": Bin.values(0),
                "zero": Bin.values(1),
                "one": Bin.values(2),
            },
            description="[CK-WALK] Walk载荷getGpa：0普通未命中/1客体页故障补取",
        ),
        CoverPointDef(
            "walk_from_hw_prefetch",
            {
                "not_applicable": Bin.values(0),
                "zero": Bin.values(1),
                "one": Bin.values(2),
            },
            description="[CK-WALK] Walk载荷fromHwPrefetch随输入",
        ),
    ),
    (
        CrossDef(
            "lane_x_conflict",
            ("lane", "conflict_kind"),
            description="[CK-CONFLICT] 路号与异页/异类型占用冲突交叉（含路3）",
        ),
        CrossDef(
            "shared_relation_x_gpa_cause",
            ("shared_relation", "gpa_cause"),
            include=(
                ("not_applicable", "gpa_fault"),
                ("not_applicable", "normal_miss"),
                ("other_page", "gpa_fault"),
                ("other_page", "normal_miss"),
                ("other_type", "normal_miss"),
                ("same_page_same_type", "gpa_fault"),
                ("same_page_same_type", "normal_miss"),
            ),
            description=(
                "[CK-WALK] 同异页/类型与普通未命中/客体页故障补取交叉。"
                "(other_type, gpa_fault) 不可达：gpa_fault 需 gpf_ms，"
                "仅 s2xlate=3 产生（s2xlate=2 被 P-WALK 排除，0/1 无二级"
                "页故障）；而补取占用记录只可能来自 s2xlate=3 候选，"
                "故 other_type 查询的 s2xlate 不等于 3，不能产生 gpa_fault。"
            ),
        ),
    ),
    description=(
        "COV-WALK：对应 FC-WALK-ISSUE (FG-RECOVERY)；观察 "
        "io_ptw_req_0..3_valid/bits_vpn/bits_s2xlate/bits_getGpa/"
        "bits_fromHwPrefetch、io_tlbreplay_0..3、io_redirect_* 与 "
        "io_robPendingPtr_*；采样于响应拍每路 Walk/Retry 观察点。"
        "有效采样条件：仅在该路响应拍（resp_valid=1）或晚取消/占用冲突观察拍采样，"
        "无候选时 dispatch=idle、其余字段取 none/not_applicable；"
        "比较位置：CK-WALK 的 M-WALK-* 候选/阻塞/互斥/载荷/记录生命周期比较与 "
        "CK-CONFLICT 的 M-CONFLICT-* 冲突 Retry/Walk 比较。"
    ),
)


COV_SIDE_DEF = CoverGroupDef(
    "COV-SIDE",
    (
        CoverPointDef(
            "lane",
            {
                "lane0": Bin.values(0),
                "lane1": Bin.values(1),
                "lane2": Bin.values(2),
                "lane3": Bin.values(3),
            },
            description="[CK-PMP] 保护观察路号（路0..3）",
        ),
        CoverPointDef(
            "protect_valid",
            {
                "invalid": Bin.values(0),
                "valid": Bin.values(1),
            },
            description="[CK-PMP] Protect有效等于响应资格或已寄存直通，可与Result独立",
        ),
        CoverPointDef(
            "protect_kind",
            {
                "not_applicable": Bin.values(0),
                "normal": Bin.values(1),
                "direct": Bin.values(2),
                "idle_direct": Bin.values(3),
            },
            description="[CK-PMP] 保护路径：无效/普通/直通有效请求/空拍或随包取消拍直通",
        ),
        CoverPointDef(
            "addr_source",
            {
                "not_applicable": Bin.values(0),
                "normal_first_paddr": Bin.values(1),
                "direct_realtime": Bin.values(2),
            },
            description="[CK-PMP] Protect地址源：无效/非直通取第一物理地址/直通取响应拍实时pmp_addr",
        ),
        CoverPointDef(
            "protect_cmd",
            {
                "not_applicable": Bin.values(0),
                "ld": Bin.values(1),
                "st": Bin.values(2),
                "instr": Bin.values(3),
                "mapped_7": Bin.values(4),
            },
            description="[CK-PMP] Protect命令：无效/读/写/指令/HLVX映射为7（含旧载荷命令）",
        ),
        CoverPointDef(
            "pmp_mode_sel",
            {
                "not_applicable": Bin.values(0),
                "data_priv": Bin.values(1),
                "virt_priv": Bin.values(2),
            },
            description="[CK-PMP] io_pmpMode选择：无效/预取或非特殊虚拟访问取延迟数据特权/否则虚拟特权",
        ),
        CoverPointDef(
            "direct_idle_cmd",
            {
                "not_applicable": Bin.values(0),
                "old_payload_cmd": Bin.values(1),
                "old_payload_hlvx7": Bin.values(2),
            },
            description="[CK-PMP] 空拍/取消拍直通路径命令来自旧载荷并按旧hlvx映射",
        ),
        CoverPointDef(
            "perf0_value",
            {
                "not_applicable": Bin.values(5),
                "zero": Bin.values(0),
                "one": Bin.values(1),
                "two": Bin.values(2),
                "three": Bin.values(3),
                "four": Bin.values(4),
            },
            description=(
                "[CK-COUNT] io_perf_0_value：四路翻译使能与前拍原始valid交集"
                "求和延迟两级零扩6位（未灌满窗口记not_applicable）"
            ),
        ),
        CoverPointDef(
            "perf1_value",
            {
                "not_applicable": Bin.values(5),
                "zero": Bin.values(0),
                "one": Bin.values(1),
                "two": Bin.values(2),
                "three": Bin.values(3),
                "four": Bin.values(4),
            },
            description=(
                "[CK-COUNT] io_perf_1_value：四路Walk有效求和延迟两级零扩6位"
                "（未灌满窗口记not_applicable）"
            ),
        ),
        CoverPointDef(
            "count_reset_phase",
            {
                "normal": Bin.values(0),
                "post_reset_unknown": Bin.values(1),
                "refilled": Bin.values(2),
            },
            description="[CK-COUNT] 计数流水复位后不假设清零，重新灌满两级后按延迟模型比较",
        ),
    ),
    (
        CrossDef(
            "cmd_x_addr_source",
            ("protect_cmd", "addr_source"),
            include=(
                ("not_applicable", "not_applicable"),
                ("ld", "normal_first_paddr"),
                ("ld", "direct_realtime"),
                ("st", "normal_first_paddr"),
                ("st", "direct_realtime"),
                ("instr", "normal_first_paddr"),
                ("instr", "direct_realtime"),
                ("mapped_7", "normal_first_paddr"),
                ("mapped_7", "direct_realtime"),
            ),
            description="[CK-PMP] 命令与地址源交叉（读/写/指令/HLVX7 × 普通第一物理地址/直通实时地址）",
        ),
    ),
    description=(
        "COV-SIDE：对应 FC-PIPE-PROTECT、FC-PIPE-COUNT (FG-API)；观察 "
        "io_pmp_0..3_valid/bits_addr/bits_cmd/io_pmpMode_0..3、"
        "io_requestor_*_req_bits_pmp_addr/no_translate 与 "
        "io_perf_0_value/io_perf_1_value；采样于响应拍每路 Protect/Count 观察点。"
        "有效采样条件：Protect 字段在每拍逐路观察（protect_valid=0 时记 not_applicable），"
        "Count 字段仅在计数两级流水已灌满后记 0..4 实际值，未灌满窗口记 not_applicable；"
        "比较位置：CK-PMP 的 M-PMP-* Protect 有效/地址/命令/模式比较与 CK-COUNT 的 "
        "M-COUNT-* 两级延迟求和比较。"
    ),
)


COVERAGE_DEFINITIONS = (
    COV_PIPE_DEF,
    COV_MAP_DEF,
    COV_FILL_DEF,
    COV_WALK_DEF,
    COV_SIDE_DEF,
)

GROUP_REQUIREMENTS = {
    "COV-PIPE": ("FC-PIPE-VALID", ("CK-ENV", "CK-VALID")),
    "COV-MAP": ("FC-MAP-ADDR/FC-MAP-EXCP", ("CK-ADDR", "CK-EXCP")),
    "COV-FILL": ("FC-FILL-WRITE", ("CK-WRITE",)),
    "COV-WALK": ("FC-WALK-ISSUE", ("CK-WALK", "CK-CONFLICT")),
    "COV-SIDE": ("FC-PIPE-PROTECT/FC-PIPE-COUNT", ("CK-PMP", "CK-COUNT")),
}


# CK -> (formal group, valid sampling condition, comparison location/planned units).
# CK-PADDR/FC-MAP-PADDR stays inferred/gap; it intentionally has no formal bin.
CK_SAMPLING_CONTRACT = {
    "CK-ENV": (
        "COV-PIPE",
        "复位释放后的启动窗口逐拍观察（两拍空请求、零直通、无返回/栅栏、Context 稳定）",
        "启动前置监视器；M-ENV-STARTUP（仅前置假设，不计 DUT 功能通过）",
    ),
    "CK-VALID": (
        "COV-PIPE",
        "自启动窗口起每拍逐路采样 n 拍 req_valid/req_bits_kill/req_kill 与 n+1 拍 resp_valid，"
        "含异步复位断言/同沿/释放恢复",
        "M-VALID-SINGLE/FOUR/CONT/IDLE/BUNDLE-KILL/LATE-KILL/KILL-COMBO/"
        "ASYNC-RESET/RESET-PRIORITY/RESET-RECOVER 独立资格模型比较",
    ),
    "CK-PMP": (
        "COV-SIDE",
        "响应拍逐路观察 Protect（protect_valid 独立于 Result；空拍/取消拍直通仍可有效）",
        "M-PMP-VALID/ADDR-NORMAL/CMD-HLVX/DIRECT-ADDR/DIRECT-ALT/"
        "DIRECT-IDLE/DIRECT-IDLE-CMD/MODE 独立保护模型比较",
    ),
    "CK-COUNT": (
        "COV-SIDE",
        "计数两级流水灌满后逐拍观察 io_perf_0/1_value；复位后未灌满窗口记 not_applicable",
        "M-COUNT-PERF0/PERF0-BOUND/PERF1/RESET 独立两级延迟求和模型比较",
    ),
    "CK-ADDR": (
        "COV-MAP",
        "仅在该路 n+1 拍 resp_valid=1 时采样（路3 仅公开 paddr_0/pbmt_0）",
        "M-ADDR-TABLE-HIT/TAG-MISMATCH/BYPASS-*/MODE-PATH/PBMT/XLATE-OFF/"
        "GPA-BASE/MASK/LANE3-REDUCED 独立页表/旁路/地址拼接模型比较",
    ),
    "CK-EXCP": (
        "COV-MAP",
        "仅在该路 n+1 拍 resp_valid=1 时采样公开 miss/fastMiss/excp_0_* 字段",
        "M-EXCP-PF-BOUND/GPF-BOUND/AF-BOUND/NOCHECK/PERM-CMD/AF-AD/PRIORITY/"
        "MASK-MISS/FASTMISS/GPA-MISS/GPA-EXCLUDE/LANE0/LANE12/LANE3-PUBLIC 独立异常模型比较",
    ),
    "CK-PADDR": (
        "none",
        "FC-MAP-PADDR/CK-PADDR 为 inferred/gap，缺 paddr_0/paddr_1 与保护地址源独立合同；不造正式 bin",
        "S-PADDR-DUAL deferred；取得原始设计文档或系统接口合同后再定义 expected",
    ),
    "CK-WRITE": (
        "COV-FILL",
        "仅在有效 Return 写入尝试、有效延迟栅栏/复位事件，或隔开旁路后的重查观察拍采样",
        "M-WRITE-ALLOW/BLOCK-CHANGE/BLOCK-FENCE/BLOCK-BUSY/NOQUEUE/BLOCK-KEEP/"
        "DEPTH/TOUCH/FENCE-RANGE/ASID/GPA-SCOPE/PRIO/MULTIHIT-MASK/"
        "NORMAL-CLEAR-MASK/RESET-VALID/RESET-HIST 影子表与独立模型比较",
    ),
    "CK-WALK": (
        "COV-WALK",
        "仅在该路响应拍（resp_valid=1）或晚取消/占用冲突观察拍采样 Walk/Retry 与载荷",
        "M-WALK-PAYLOAD/S2XLATE-ENC/MUTEX/BLOCK-RETURN/NODUP/LATE-KILL/"
        "LANE3-NOLATE/GPA-ISSUE/GPA-EXCLUDE/GPA-PRECHECK/ROB-QUAL/MABUF/"
        "CLEAN-USE/NONCLEAR/COUNTER/RESET 独立候选/阻塞/记录模型比较",
    ),
    "CK-CONFLICT": (
        "COV-WALK",
        "共享 GPA 补取占用期间无晚取消的候选响应拍，逐路采样 conflict_kind/lane 交叉",
        "M-CONFLICT-OTHER-PAGE/OTHER-TYPE/LANE3 冲突 Retry 高且 Walk 低比较",
    ),
}


class CoverageModel:
    """Instantiate and sample the formal TLB_1 coverage groups.

    The environment/monitor owns one instance and calls the matching
    ``sample_*`` entry once per real DUT observation (after snapshot capture,
    in the same consumption path as comparison).  Formal groups keep
    ``capture=True`` so the same-round functional coverage JSON reports them.
    """

    def __init__(self, *, run_id=None, run_metadata=None):
        kwargs = {"run_id": run_id, "run_metadata": run_metadata}
        self.pipe = COV_PIPE_DEF.instantiate("TLB_1.COV-PIPE", **kwargs)
        self.map = COV_MAP_DEF.instantiate("TLB_1.COV-MAP", **kwargs)
        self.fill = COV_FILL_DEF.instantiate("TLB_1.COV-FILL", **kwargs)
        self.walk = COV_WALK_DEF.instantiate("TLB_1.COV-WALK", **kwargs)
        self.side = COV_SIDE_DEF.instantiate("TLB_1.COV-SIDE", **kwargs)

    @property
    def groups(self):
        return [self.pipe, self.map, self.fill, self.walk, self.side]

    def sample_pipe(
        self,
        *,
        lane,
        startup_phase,
        issue_count,
        lane_continuity,
        cancel_kind,
        reset_event,
        resp_valid,
    ):
        return self.pipe.sample(
            {
                "lane": lane,
                "startup_phase": startup_phase,
                "issue_count": issue_count,
                "lane_continuity": lane_continuity,
                "cancel_kind": cancel_kind,
                "reset_event": reset_event,
                "resp_valid": resp_valid,
            }
        )

    def sample_map(
        self,
        *,
        lane,
        priv,
        xlate_mode,
        addr_kind,
        excp_kind,
        precheck_case,
        perm_case,
        priority_case,
        fast_miss,
        internal_cause,
        gpa_exclude,
    ):
        return self.map.sample(
            {
                "lane": lane,
                "priv": priv,
                "xlate_mode": xlate_mode,
                "addr_kind": addr_kind,
                "excp_kind": excp_kind,
                "precheck_case": precheck_case,
                "perm_case": perm_case,
                "priority_case": priority_case,
                "fast_miss": fast_miss,
                "internal_cause": internal_cause,
                "gpa_exclude": gpa_exclude,
            }
        )

    def sample_fill(
        self,
        *,
        table_level,
        write_gate,
        return_fence_overlap,
        noqueue_check,
        keep_existing,
        replace_kind,
        fence_category,
        fence_scope,
        mask_case,
        reset_event,
    ):
        return self.fill.sample(
            {
                "table_level": table_level,
                "write_gate": write_gate,
                "return_fence_overlap": return_fence_overlap,
                "noqueue_check": noqueue_check,
                "keep_existing": keep_existing,
                "replace_kind": replace_kind,
                "fence_category": fence_category,
                "fence_scope": fence_scope,
                "mask_case": mask_case,
                "reset_event": reset_event,
            }
        )

    def sample_walk(
        self,
        *,
        lane,
        dispatch,
        candidate_cause,
        block_reason,
        late_kill_case,
        gpa_eligibility,
        shared_relation,
        gpa_cause,
        shared_cleanup,
        public_miss_masked,
        conflict_kind,
        walk_s2xlate,
        walk_get_gpa,
        walk_from_hw_prefetch,
    ):
        return self.walk.sample(
            {
                "lane": lane,
                "dispatch": dispatch,
                "candidate_cause": candidate_cause,
                "block_reason": block_reason,
                "late_kill_case": late_kill_case,
                "gpa_eligibility": gpa_eligibility,
                "shared_relation": shared_relation,
                "gpa_cause": gpa_cause,
                "shared_cleanup": shared_cleanup,
                "public_miss_masked": public_miss_masked,
                "conflict_kind": conflict_kind,
                "walk_s2xlate": walk_s2xlate,
                "walk_get_gpa": walk_get_gpa,
                "walk_from_hw_prefetch": walk_from_hw_prefetch,
            }
        )

    def sample_side(
        self,
        *,
        lane,
        protect_valid,
        protect_kind,
        addr_source,
        protect_cmd,
        pmp_mode_sel,
        direct_idle_cmd,
        perf0_value,
        perf1_value,
        count_reset_phase,
    ):
        return self.side.sample(
            {
                "lane": lane,
                "protect_valid": protect_valid,
                "protect_kind": protect_kind,
                "addr_source": addr_source,
                "protect_cmd": protect_cmd,
                "pmp_mode_sel": pmp_mode_sel,
                "direct_idle_cmd": direct_idle_cmd,
                "perf0_value": perf0_value,
                "perf1_value": perf1_value,
                "count_reset_phase": count_reset_phase,
            }
        )
