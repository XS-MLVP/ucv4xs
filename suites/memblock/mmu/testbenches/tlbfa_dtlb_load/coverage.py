"""TLBFA_1 functional coverage model.

覆盖组按设计规格的行为族与验证规格检查点组织。每个覆盖点/交叉的
description 以 ``[CK-...]`` 字面量开头，声明其与验证规格检查点的关联。

本文件只声明覆盖定义与采样入口，不声称任何运行命中或验证通过：

- 正式组以默认 ``capture=True`` 在模块加载时实例化，由后续环境阶段在
  真实 DUT 快照上通过本模块的 ``sample_*`` 入口手工采样。
- 采样值来自 Monitor 捕获的真实请求/响应/写/控制快照，而不是独立预期。
- 读响应在请求拍的下一个上升沿后采样；空泡拍按延迟一拍请求历史判定。
- 覆盖计数只说明情况出现过；字段正确性由独立比较器/断言决定。
"""

from toffee import Bin, CoverGroupDef, CoverPointDef, CrossDef, Iff

LANE_BINS = {f"lane{k}": Bin.values(f"lane{k}") for k in range(4)}
SUBPAGE_BINS = {f"sub{k}": Bin.values(f"sub{k}") for k in range(8)}


COLD_GROUP = CoverGroupDef(
    "tlbfa1.cold_table",
    (
        CoverPointDef(
            "lane",
            LANE_BINS,
            description="[CK-COLD] 空表查询的读路编号（请求拍 valid 与下一拍响应采样）",
        ),
        CoverPointDef(
            "pattern",
            {
                "perlane": Bin.values("perlane"),
                "all4": Bin.values("all4"),
            },
            description="[CK-COLD] 空表查询形态：逐路单独请求或四读路并发请求",
        ),
        CoverPointDef(
            "cycle_kind",
            {
                "request": Bin.values("request"),
                "bubble": Bin.values("bubble"),
            },
            description="[CK-COLD] 空表窗口中的有效请求拍与请求后空泡拍",
        ),
    ),
    (
        CrossDef(
            "pattern_x_lane",
            ("pattern", "lane"),
            description="[CK-COLD] 四读路在逐路与四路并发两种空表查询形态下均被覆盖",
        ),
    ),
    description="REQ-COLD 空表查询覆盖组。",
)
COLD = COLD_GROUP.instantiate("tlbfa1.cold_table")


RESPONSE_GROUP = CoverGroupDef(
    "tlbfa1.response_timing",
    (
        CoverPointDef(
            "lane",
            LANE_BINS,
            description="[CK-RESP-TIMING] 按延迟一拍请求历史采样的读路编号",
        ),
        CoverPointDef(
            "phase",
            {
                "request_response": Bin.values("request_response"),
                "bubble_after_request": Bin.values("bubble_after_request"),
            },
            description="[CK-RESP-TIMING] 有效请求的下一拍响应与请求后空泡拍",
        ),
    ),
    (
        CrossDef(
            "lane_x_phase",
            ("lane", "phase"),
            description="[CK-RESP-TIMING] 四读路各覆盖有效请求响应与空泡不消费窗口",
        ),
    ),
    description="REQ-RESP-TIMING 固定延迟一拍与空泡窗口覆盖组。",
)
RESPONSE = RESPONSE_GROUP.instantiate("tlbfa1.response_timing")


RESET_GROUP = CoverGroupDef(
    "tlbfa1.reset",
    (
        CoverPointDef(
            "phase",
            {
                "pre_reset_hit": Bin.values("pre_reset_hit"),
                "after_reset_miss": Bin.values("after_reset_miss"),
                "rewrite_hit": Bin.values("rewrite_hit"),
                "rewrite_old_miss": Bin.values("rewrite_old_miss"),
            },
            description="[CK-RESET] 复位前命中、复位后失配、重写后命中与旧项失配阶段",
        ),
        CoverPointDef(
            "lane",
            LANE_BINS,
            description="[CK-RESET] 复位后查询轮转的读路编号",
        ),
    ),
    description="REQ-RESET 高有效复位清 valid 与重写恢复覆盖组。",
)
RESET = RESET_GROUP.instantiate("tlbfa1.reset")


SECTOR_GROUP = CoverGroupDef(
    "tlbfa1.sector",
    (
        CoverPointDef(
            "subpage",
            SUBPAGE_BINS,
            description="[CK-SECTOR] 请求 VPN[2:0] 选择的 4 KiB 子页索引",
        ),
        CoverPointDef(
            "valididx_bitmap",
            {
                "bit2_only": Bin.values("bit2_only"),
                "bits_0_5_7": Bin.values("bits_0_5_7"),
            },
            description="[CK-SECTOR] 两组写入 valididx 位图",
        ),
        CoverPointDef(
            "select_result",
            {
                "selected_hit": Bin.values("selected_hit"),
                "unselected_miss": Bin.values("unselected_miss"),
            },
            description="[CK-SECTOR] 被 valididx 选中子页命中与未选中子页失配",
        ),
        CoverPointDef(
            "query_kind",
            {
                "leaf": Bin.values("leaf"),
                "eight_sub": Bin.values("eight_sub"),
                "samepage_concurrent": Bin.values("samepage_concurrent"),
                "diffpage_concurrent": Bin.values("diffpage_concurrent"),
            },
            description="[CK-SECTOR] 单笔叶项查询、8 子页扫描、同页并发与异页并发",
        ),
        CoverPointDef(
            "lane",
            LANE_BINS,
            description="[CK-SECTOR] 响应采样读路编号",
        ),
    ),
    (
        CrossDef(
            "bitmap_x_subpage",
            ("valididx_bitmap", "subpage"),
            description="[CK-SECTOR] 两组位图下 8 个子页均被查询",
        ),
        CrossDef(
            "bitmap_x_select_result",
            ("valididx_bitmap", "select_result"),
            description="[CK-SECTOR] 每组位图均同时出现选中命中与未选中失配",
        ),
    ),
    description="REQ-SECTOR 4 KiB 子页选择与属性透传覆盖组。",
)
SECTOR = SECTOR_GROUP.instantiate("tlbfa1.sector")


ID_GROUP = CoverGroupDef(
    "tlbfa1.identity",
    (
        CoverPointDef(
            "lane",
            LANE_BINS,
            description="[CK-ID] 标识匹配查询的读路编号",
        ),
        CoverPointDef(
            "mode",
            {
                "mode0": Bin.values("mode0"),
                "mode1": Bin.values("mode1"),
            },
            description="[CK-ID] 模式 0 与虚拟模式 1 的标识查询",
        ),
        CoverPointDef(
            "global_entry",
            {
                "non_global": Bin.values("non_global"),
                "global": Bin.values("global"),
            },
            description="[CK-ID] 条目 perm_g 全局/非全局属性",
        ),
        CoverPointDef(
            "asid_relation",
            {
                "match": Bin.values("match"),
                "mismatch": Bin.values("mismatch"),
            },
            description="[CK-ID] 当前模式 ASID 与条目 ASID 的匹配关系",
        ),
        CoverPointDef(
            "vmid_relation",
            {
                "match": Bin.values("match"),
                "mismatch": Bin.values("mismatch"),
            },
            iff=Iff.equals("mode", "mode1"),
            description="[CK-ID] 非零模式 VMID 匹配关系",
        ),
        CoverPointDef(
            "id_case",
            {
                "non_global_asid_match": Bin.values("non_global_asid_match"),
                "non_global_asid_mismatch": Bin.values("non_global_asid_mismatch"),
                "non_global_asid_restore": Bin.values("non_global_asid_restore"),
                "global_asid_match": Bin.values("global_asid_match"),
                "global_asid_other": Bin.values("global_asid_other"),
                "non_global_vmid_match": Bin.values("non_global_vmid_match"),
                "non_global_vmid_mismatch": Bin.values("non_global_vmid_mismatch"),
                "non_global_vmid_restore": Bin.values("non_global_vmid_restore"),
                "global_vmid_match": Bin.values("global_vmid_match"),
                "global_vmid_mismatch": Bin.values("global_vmid_mismatch"),
            },
            description="[CK-ID] CK-ID 场景中的单变量标识对照步骤",
        ),
    ),
    (
        CrossDef(
            "global_x_asid",
            ("global_entry", "asid_relation"),
            description="[CK-ID] 全局/非全局项与 ASID 匹配/失配交叉",
        ),
        CrossDef(
            "global_x_vmid",
            ("global_entry", "vmid_relation"),
            iff=Iff.equals("mode", "mode1"),
            description="[CK-ID] 非零模式下全局/非全局项与 VMID 匹配/失配交叉",
        ),
    ),
    description="REQ-ID ASID/全局豁免/VMID 标识匹配覆盖组。",
)
IDENTITY = ID_GROUP.instantiate("tlbfa1.identity")


PAGE_GROUP = CoverGroupDef(
    "tlbfa1.page",
    (
        CoverPointDef(
            "level",
            {
                "level1": Bin.values("level1"),
                "level2": Bin.values("level2"),
                "level3": Bin.values("level3"),
                "n1": Bin.values("n1"),
            },
            description="[CK-PAGE] 大页 level 1/2/3 与 N=1 零级条目类别",
        ),
        CoverPointDef(
            "boundary",
            {
                "base": Bin.values("base"),
                "middle": Bin.values("middle"),
                "last": Bin.values("last"),
                "adjacent_out": Bin.values("adjacent_out"),
                "intra": Bin.values("intra"),
            },
            description="[CK-PAGE] 对齐区内基准/中间/末页/组内变化与相邻页边界外查询",
        ),
        CoverPointDef(
            "page_result",
            {
                "hit": Bin.values("hit"),
                "miss": Bin.values("miss"),
            },
            description="[CK-PAGE] 边界内命中与边界外失配",
        ),
        CoverPointDef(
            "lane",
            LANE_BINS,
            description="[CK-PAGE] 大页/N 查询的读路编号",
        ),
    ),
    (
        CrossDef(
            "level_x_boundary",
            ("level", "boundary"),
            include=(
                ("level1", "base"),
                ("level1", "middle"),
                ("level1", "last"),
                ("level1", "adjacent_out"),
                ("level2", "base"),
                ("level2", "middle"),
                ("level2", "last"),
                ("level2", "adjacent_out"),
                ("level3", "base"),
                ("level3", "middle"),
                ("level3", "last"),
                ("level3", "adjacent_out"),
                ("n1", "base"),
                ("n1", "middle"),
                ("n1", "last"),
                ("n1", "adjacent_out"),
                ("n1", "intra"),
            ),
            description="[CK-PAGE] 各级大页与 N=1 的区内偏移、末页和边界外交叉",
        ),
        CrossDef(
            "level_x_result",
            ("level", "page_result"),
            description="[CK-PAGE] 各级均覆盖边界内命中与边界外失配",
        ),
    ),
    description="REQ-PAGE 大页/N 对齐与 PPN 低位替换覆盖组。",
)
PAGE = PAGE_GROUP.instantiate("tlbfa1.page")


PAGE_WRITE_GROUP = CoverGroupDef(
    "tlbfa1.page_write",
    (
        CoverPointDef(
            "write_kind",
            {
                "super_level1": Bin.values("super_level1"),
                "super_level2": Bin.values("super_level2"),
                "super_level3": Bin.values("super_level3"),
                "n1": Bin.values("n1"),
                "leaf4k": Bin.values("leaf4k"),
            },
            description="[CK-PAGE-WRITE] 写入条目类别：level1/2/3、n=1 与 4 KiB 叶项对照",
        ),
        CoverPointDef(
            "valididx_input",
            {
                "all_zero": Bin.values("all_zero"),
                "partial": Bin.values("partial"),
            },
            description="[CK-PAGE-WRITE] 写口 s1_valididx 输入全 0 与部分置位对照",
        ),
        CoverPointDef(
            "post_write_result",
            {
                "hit": Bin.values("hit"),
                "miss": Bin.values("miss"),
            },
            description="[CK-PAGE-WRITE] 写后隔拍同页子页查询命中/失配观察",
        ),
        CoverPointDef(
            "lane",
            LANE_BINS,
            description="[CK-PAGE-WRITE] 写后查询读路编号",
        ),
    ),
    description="REQ-PAGE-WRITE 超页/N=1 写入子项位展开特征化覆盖组（inferred）。",
)
PAGE_WRITE = PAGE_WRITE_GROUP.instantiate("tlbfa1.page_write")


CLEAR_GROUP = CoverGroupDef(
    "tlbfa1.clear",
    (
        CoverPointDef(
            "clear_case",
            {
                "pre_fence_hit": Bin.values("pre_fence_hit"),
                "post_fence_miss": Bin.values("post_fence_miss"),
                "samecycle_old_hit": Bin.values("samecycle_old_hit"),
                "after_new_miss": Bin.values("after_new_miss"),
                "rewrite_hit": Bin.values("rewrite_hit"),
            },
            description="[CK-CLEAR] 冲刷前命中、沿后失配、同拍旧读命中、沿后新读失配与重写恢复",
        ),
        CoverPointDef(
            "fence_kind",
            {
                "global_normal": Bin.values("global_normal"),
            },
            description="[CK-CLEAR] 普通全局 sfence(rs1=rs2=1,hv=hg=0)",
        ),
        CoverPointDef(
            "lane",
            LANE_BINS,
            description="[CK-CLEAR] 冲刷相关查询的读路编号",
        ),
    ),
    description="REQ-CLEAR 普通全局 sfence 与恢复覆盖组。",
)
CLEAR = CLEAR_GROUP.instantiate("tlbfa1.clear")


COLLISION_GROUP = CoverGroupDef(
    "tlbfa1.collision",
    (
        CoverPointDef(
            "collision_case",
            {
                "sameway_old_samecycle_miss": Bin.values("sameway_old_samecycle_miss"),
                "sameway_new_samecycle_miss": Bin.values("sameway_new_samecycle_miss"),
                "sameway_next_new_hit": Bin.values("sameway_next_new_hit"),
                "sameway_next_old_miss": Bin.values("sameway_next_old_miss"),
                "diffway_samecycle_hit": Bin.values("diffway_samecycle_hit"),
                "diffway_after_old_hit": Bin.values("diffway_after_old_hit"),
                "diffway_after_new_hit": Bin.values("diffway_after_new_hit"),
                "crosslane_lane0_old_miss": Bin.values("crosslane_lane0_old_miss"),
                "crosslane_lane1_new_miss": Bin.values("crosslane_lane1_new_miss"),
                "crosslane_lane2_unaffected_hit": Bin.values("crosslane_lane2_unaffected_hit"),
                "crosslane_lane3_miss": Bin.values("crosslane_lane3_miss"),
                "crosslane_next_new_hit": Bin.values("crosslane_next_new_hit"),
            },
            description="[CK-COLLISION] 同路旧目标排除、无同沿旁路、异路与跨路组合步骤",
        ),
        CoverPointDef(
            "write_relation",
            {
                "same_way": Bin.values("same_way"),
                "different_way": Bin.values("different_way"),
            },
            description="[CK-COLLISION] 同拍写目标与查询路同路/异路关系",
        ),
        CoverPointDef(
            "lane",
            LANE_BINS,
            description="[CK-COLLISION] 同拍请求采样读路编号",
        ),
    ),
    description="REQ-COLLISION 同拍读写与跨路无串扰覆盖组。",
)
COLLISION = COLLISION_GROUP.instantiate("tlbfa1.collision")


WAY_GROUP = CoverGroupDef(
    "tlbfa1.way",
    (
        CoverPointDef(
            "way_case",
            {
                "way0_touch": Bin.values("way0_touch"),
                "way47_touch": Bin.values("way47_touch"),
                "double_hit_suppressed": Bin.values("double_hit_suppressed"),
                "rewrite_recovery": Bin.values("rewrite_recovery"),
            },
            description="[CK-WAY] way0/way47 单命中触摸、双命中抑制与重写恢复",
        ),
        CoverPointDef(
            "touch_way",
            {
                "way0": Bin.values("way0"),
                "way47": Bin.values("way47"),
                "way_other": Bin.values("way_other"),
            },
            iff=Iff.equals("touch_valid", "1"),
            description="[CK-WAY] 单命中触摸路号编码类别",
        ),
        CoverPointDef(
            "multi_hit",
            {
                "0": Bin.values("0"),
                "1": Bin.values("1"),
            },
            description="[CK-WAY] 响应拍 io_multiHit 汇总位",
        ),
        CoverPointDef(
            "touch_valid",
            {
                "0": Bin.values("0"),
                "1": Bin.values("1"),
            },
            description="[CK-WAY] 响应拍 io_access_k_touch_ways_valid",
        ),
        CoverPointDef(
            "lane",
            LANE_BINS,
            description="[CK-WAY] 响应采样读路编号",
        ),
    ),
    description="REQ-WAY way 身份、触摸编码与多命中抑制覆盖组。",
)
WAY = WAY_GROUP.instantiate("tlbfa1.way")


S2MATCH_GROUP = CoverGroupDef(
    "tlbfa1.s2match",
    (
        CoverPointDef(
            "s2xlate_mode",
            {
                "mode0": Bin.values("mode0"),
                "mode1": Bin.values("mode1"),
                "mode2": Bin.values("mode2"),
                "mode3": Bin.values("mode3"),
            },
            description="[CK-S2MATCH] 读请求 s2xlate 模式 0/1/2/3",
        ),
        CoverPointDef(
            "match_case",
            {
                "mode_match": Bin.values("mode_match"),
                "mode_mismatch": Bin.values("mode_mismatch"),
                "asid_vsatp_match": Bin.values("asid_vsatp_match"),
                "asid_vsatp_mismatch": Bin.values("asid_vsatp_mismatch"),
                "mode2_asid_any": Bin.values("mode2_asid_any"),
                "vmid_match": Bin.values("vmid_match"),
                "vmid_mismatch": Bin.values("vmid_mismatch"),
                "pteidx_selected_hit": Bin.values("pteidx_selected_hit"),
                "pteidx_unselected_miss": Bin.values("pteidx_unselected_miss"),
                "super_pteidx_exempt": Bin.values("super_pteidx_exempt"),
                "n_pteidx_exempt": Bin.values("n_pteidx_exempt"),
            },
            description="[CK-S2MATCH] 模式/ASID 来源/VMID/pteidx 与超页 N 豁免特征化步骤",
        ),
        CoverPointDef(
            "hit",
            {
                "hit": Bin.values("hit"),
                "miss": Bin.values("miss"),
            },
            description="[CK-S2MATCH] 模式匹配相关命中与失配观察",
        ),
        CoverPointDef(
            "lane",
            LANE_BINS,
            description="[CK-S2MATCH] 查询读路编号",
        ),
    ),
    description="REQ-S2MATCH 二级翻译模式匹配特征化覆盖组（inferred）。",
)
S2MATCH = S2MATCH_GROUP.instantiate("tlbfa1.s2match")


S2FIELDS_GROUP = CoverGroupDef(
    "tlbfa1.s2fields",
    (
        CoverPointDef(
            "write_mode",
            {
                "mode0": Bin.values("mode0"),
                "mode1": Bin.values("mode1"),
                "mode2": Bin.values("mode2"),
                "mode3": Bin.values("mode3"),
            },
            description="[CK-S2FIELDS] 写口 s2xlate 模式 0/1/2/3",
        ),
        CoverPointDef(
            "read_lane",
            LANE_BINS,
            description="[CK-S2FIELDS] 写后查询读路编号",
        ),
        CoverPointDef(
            "field_source_family",
            {
                "s1_mode_0_1": Bin.values("s1_mode_0_1"),
                "s2_mode_2_3": Bin.values("s2_mode_2_3"),
            },
            description="[CK-S2FIELDS] s1/s2 字段来源族观察",
        ),
        CoverPointDef(
            "stage1_observable",
            {
                "yes_lane012": Bin.values("yes_lane012"),
                "no_lane3_obs_gap": Bin.values("no_lane3_obs_gap"),
            },
            description="[CK-S2FIELDS] 读口 0/1/2 可观察二级字段，读口 3 受 OBS-RESP3 限缩",
        ),
    ),
    description="REQ-S2FIELDS 双阶段写字段与响应映射特征化覆盖组（inferred）。",
)
S2FIELDS = S2FIELDS_GROUP.instantiate("tlbfa1.s2fields")


PREFETCH_GROUP = CoverGroupDef(
    "tlbfa1.prefetch",
    (
        CoverPointDef(
            "prefetch_case",
            {
                "prefetch_entry_reject_nonprefetch_req": Bin.values("prefetch_entry_reject_nonprefetch_req"),
                "prefetch_entry_prefetch_req": Bin.values("prefetch_entry_prefetch_req"),
                "normal_entry_perm_pf_not_rejected": Bin.values("normal_entry_perm_pf_not_rejected"),
                "pfclear_with_refresh_clears": Bin.values("pfclear_with_refresh_clears"),
                "pfclear_without_refresh": Bin.values("pfclear_without_refresh"),
                "no_pfclear_control": Bin.values("no_pfclear_control"),
            },
            description="[CK-PREF] 预取项拒绝、预取请求与 pfClear/pfRefresh_enable 组合步骤",
        ),
        CoverPointDef(
            "entry_from_hw_prefetch",
            {
                "0": Bin.values("0"),
                "1": Bin.values("1"),
            },
            description="[CK-PREF] 写入条目的 fromHwPrefetch 标记",
        ),
        CoverPointDef(
            "req_from_hw_prefetch",
            {
                "0": Bin.values("0"),
                "1": Bin.values("1"),
            },
            description="[CK-PREF] 读请求的 fromHwPrefetch 标记",
        ),
        CoverPointDef(
            "pf_clear",
            {
                "0": Bin.values("0"),
                "1": Bin.values("1"),
            },
            description="[CK-PREF] io_pfClear 控制输入",
        ),
        CoverPointDef(
            "pf_refresh_enable",
            {
                "0": Bin.values("0"),
                "1": Bin.values("1"),
            },
            description="[CK-PREF] io_csr_pfRefresh_enable 控制输入",
        ),
        CoverPointDef(
            "lane",
            LANE_BINS,
            description="[CK-PREF] 预取相关查询读路编号",
        ),
    ),
    (
        CrossDef(
            "pfclear_x_refresh",
            ("pf_clear", "pf_refresh_enable"),
            include=(
                ("0", "0"),
                ("1", "0"),
                ("1", "1"),
            ),
            description="[CK-PREF] 清除组合控制：两者为 0、仅 pfClear、pfClear 且 refresh 使能",
        ),
    ),
    description="REQ-PREFETCH 预取拒绝与刷新清除特征化覆盖组（inferred）。",
)
PREFETCH = PREFETCH_GROUP.instantiate("tlbfa1.prefetch")


MULTIHIT_GROUP = CoverGroupDef(
    "tlbfa1.multihit",
    (
        CoverPointDef(
            "multihit_case",
            {
                "double_hit_suppressed": Bin.values("double_hit_suppressed"),
                "double_after_clear_recheck": Bin.values("double_after_clear_recheck"),
                "crosslane_lane0_double_suppressed": Bin.values("crosslane_lane0_double_suppressed"),
                "crosslane_lane1_single_hit": Bin.values("crosslane_lane1_single_hit"),
                "crosslane_lane2_miss": Bin.values("crosslane_lane2_miss"),
                "crosslane_lane3_bubble": Bin.values("crosslane_lane3_bubble"),
                "crosslane_rotated_double_suppressed": Bin.values("crosslane_rotated_double_suppressed"),
            },
            description="[CK-MULTIHIT] 双路命中抑制、清除后重查与多口并发步骤",
        ),
        CoverPointDef(
            "io_multi_hit",
            {
                "0": Bin.values("0"),
                "1": Bin.values("1"),
            },
            description="[CK-MULTIHIT] 响应拍 io_multiHit 汇总位",
        ),
        CoverPointDef(
            "hit",
            {
                "hit": Bin.values("hit"),
                "miss": Bin.values("miss"),
            },
            description="[CK-MULTIHIT] 各读路响应 hit 观测",
        ),
        CoverPointDef(
            "lane",
            LANE_BINS,
            description="[CK-MULTIHIT] 多口并发采样读路编号",
        ),
    ),
    description="REQ-MULTIHIT 多路命中抑制与清除恢复特征化覆盖组（inferred）。",
)
MULTIHIT = MULTIHIT_GROUP.instantiate("tlbfa1.multihit")


TOUCH_GROUP = CoverGroupDef(
    "tlbfa1.touch",
    (
        CoverPointDef(
            "touch_case",
            {
                "write_way0": Bin.values("write_way0"),
                "write_way47": Bin.values("write_way47"),
                "write_way_mid": Bin.values("write_way_mid"),
                "write_pulse_next_cycle_drop": Bin.values("write_pulse_next_cycle_drop"),
                "samecycle_write_over_read_hit": Bin.values("samecycle_write_over_read_hit"),
                "read_only_hit_touch": Bin.values("read_only_hit_touch"),
            },
            description="[CK-TOUCH] 写触摸、写脉冲回落、同拍写+命中与仅命中触摸步骤",
        ),
        CoverPointDef(
            "touch_valid",
            {
                "0": Bin.values("0"),
                "1": Bin.values("1"),
            },
            description="[CK-TOUCH] io_access_k_touch_ways_valid 观测",
        ),
        CoverPointDef(
            "touch_way",
            {
                "way0": Bin.values("way0"),
                "way47": Bin.values("way47"),
                "way_other": Bin.values("way_other"),
            },
            iff=Iff.equals("touch_valid", "1"),
            description="[CK-TOUCH] 触摸输出路号类别",
        ),
        CoverPointDef(
            "lane",
            LANE_BINS,
            description="[CK-TOUCH] 触摸输出采样读路编号",
        ),
    ),
    description="REQ-TOUCH 触摸路输出与优先级特征化覆盖组（inferred）。",
)
TOUCH = TOUCH_GROUP.instantiate("tlbfa1.touch")


FORMAL_GROUPS = (
    COLD,
    RESPONSE,
    RESET,
    SECTOR,
    IDENTITY,
    PAGE,
    PAGE_WRITE,
    CLEAR,
    COLLISION,
    WAY,
    S2MATCH,
    S2FIELDS,
    PREFETCH,
    MULTIHIT,
    TOUCH,
)

SAMPLING_ENTRIES = {
    "tlbfa1.cold_table": ("sample_cold", "CK-COLD", "空表请求拍与请求后空泡拍"),
    "tlbfa1.response_timing": ("sample_response_timing", "CK-RESP-TIMING", "延迟一拍请求历史采样响应拍"),
    "tlbfa1.reset": ("sample_reset", "CK-RESET", "复位前/复位后/重写后的响应拍"),
    "tlbfa1.sector": ("sample_sector", "CK-SECTOR", "写后隔拍子页查询响应拍"),
    "tlbfa1.identity": ("sample_id", "CK-ID", "标识匹配查询响应拍"),
    "tlbfa1.page": ("sample_page", "CK-PAGE", "大页/N 边界查询响应拍"),
    "tlbfa1.page_write": ("sample_page_write", "CK-PAGE-WRITE", "写后隔拍子页查询响应拍"),
    "tlbfa1.clear": ("sample_clear", "CK-CLEAR", "普通全局 sfence 前后与同拍查询响应拍"),
    "tlbfa1.collision": ("sample_collision", "CK-COLLISION", "同拍读写查询与后续查询响应拍"),
    "tlbfa1.way": ("sample_way", "CK-WAY", "单命中/双命中响应拍与 touch 输出"),
    "tlbfa1.s2match": ("sample_s2match", "CK-S2MATCH", "s2xlate 模式匹配查询响应拍"),
    "tlbfa1.s2fields": ("sample_s2fields", "CK-S2FIELDS", "写后隔拍双阶段字段查询响应拍"),
    "tlbfa1.prefetch": ("sample_prefetch", "CK-PREF", "预取相关写/查询响应拍"),
    "tlbfa1.multihit": ("sample_multihit", "CK-MULTIHIT", "多口并发与双命中响应拍"),
    "tlbfa1.touch": ("sample_touch", "CK-TOUCH", "写后一拍与命中响应拍 touch 输出"),
}

TRACEABILITY = {
    "tlbfa1.cold_table": {
        "requirement": "REQ-COLD",
        "checkpoint": "CK-COLD",
        "basis": "confirmed",
        "scenarios": ("S-COLD-PERLANE", "S-COLD-ALL4"),
        "matrix_units": ("M-COLD-PERLANE", "M-COLD-ALL4"),
        "sampling_condition": "复位释放后空表；请求拍 io_r_req_k_valid=1 或请求后空泡拍，按延迟一拍请求历史归属",
        "comparison_location": "S-COLD-* 的独立空表模型在请求后下一拍比较 hit=0（M-COLD-*）",
    },
    "tlbfa1.response_timing": {
        "requirement": "REQ-RESP-TIMING",
        "checkpoint": "CK-RESP-TIMING",
        "basis": "confirmed",
        "scenarios": ("S-RESP-FIXED1", "S-RESP-BUBBLE"),
        "matrix_units": ("M-RESP-FIXED1", "M-RESP-BUBBLE"),
        "sampling_condition": "仅当上一拍对应读路 valid=1 时记为 request_response；上拍 valid=0 记为 bubble_after_request，不消费残留 hit",
        "comparison_location": "S-RESP-* 的独立延迟一拍请求历史模型在下一拍比较 hit 与导出字段（M-RESP-*）",
    },
    "tlbfa1.reset": {
        "requirement": "REQ-RESET",
        "checkpoint": "CK-RESET",
        "basis": "confirmed",
        "scenarios": ("S-RESET-CLEAR", "S-RESET-REWRITE"),
        "matrix_units": ("M-RESET-CLEAR", "M-RESET-REWRITE"),
        "sampling_condition": "复位前有效项命中拍、复位后未写查询拍、重写后新/旧 VPN 查询拍",
        "comparison_location": "S-RESET-* 的独立复位清 v+写覆盖模型在下一拍比较 hit 与字段（M-RESET-*）",
    },
    "tlbfa1.sector": {
        "requirement": "REQ-SECTOR",
        "checkpoint": "CK-SECTOR",
        "basis": "confirmed",
        "scenarios": ("S-SECTOR-LEAF", "S-SECTOR-8SUB", "S-SECTOR-CONCURRENT"),
        "matrix_units": (
            "M-SECTOR-HIT",
            "M-SECTOR-MISS-UNSEL",
            "M-SECTOR-FIELDS",
            "M-SECTOR-8SUB-HIT",
            "M-SECTOR-PPN-SELECT",
            "M-SECTOR-SAMEPAGE-CONC",
            "M-SECTOR-DIFFPAGE-CONC",
        ),
        "sampling_condition": "写后隔拍合法读请求的下一拍响应；VPN[2:0] 决定子页，valididx 决定选中/未选中",
        "comparison_location": "S-SECTOR-* 的独立子页选择与 PPN 拼接模型比较 hit/ppn_0/perm/pbmt/g_*（M-SECTOR-*）",
    },
    "tlbfa1.identity": {
        "requirement": "REQ-ID",
        "checkpoint": "CK-ID",
        "basis": "confirmed",
        "scenarios": ("S-ID-ASID", "S-ID-GLOBAL", "S-ID-VMID"),
        "matrix_units": (
            "M-ID-ASID-MATCH",
            "M-ID-ASID-MISMATCH",
            "M-ID-ASID-RESTORE",
            "M-ID-GLOBAL-ASID",
            "M-ID-VMID-MATCH",
            "M-ID-VMID-MISMATCH",
            "M-ID-GLOBAL-VMID",
        ),
        "sampling_condition": "合法查询拍下一拍响应；mode1 才采样 VMID 匹配关系（mode0 由 Iff 门控）",
        "comparison_location": "S-ID-* 的独立标识模型比较 hit 与字段；VMID/ASID 单变量对照（M-ID-*）",
    },
    "tlbfa1.page": {
        "requirement": "REQ-PAGE",
        "checkpoint": "CK-PAGE",
        "basis": "confirmed",
        "scenarios": ("S-PAGE-L1", "S-PAGE-L2", "S-PAGE-L3", "S-PAGE-N"),
        "matrix_units": (
            "M-PAGE-L1-HIT",
            "M-PAGE-L1-PPN",
            "M-PAGE-L1-LAST",
            "M-PAGE-L1-ADJ",
            "M-PAGE-L2-HIT",
            "M-PAGE-L2-PPN",
            "M-PAGE-L2-LAST",
            "M-PAGE-L2-ADJ",
            "M-PAGE-L3-HIT",
            "M-PAGE-L3-PPN",
            "M-PAGE-L3-LAST",
            "M-PAGE-L3-ADJ",
            "M-PAGE-N-HIT",
            "M-PAGE-N-PPN",
            "M-PAGE-N-LAST",
            "M-PAGE-N-ADJ",
        ),
        "sampling_condition": "独立复位写入合法大页/N 项后隔拍查询的下一拍响应；boundary 由 VPN 相对对齐区位置决定",
        "comparison_location": "S-PAGE-* 的独立大页对齐拼接模型比较 hit 与 ppn_0 低位（M-PAGE-*）",
    },
    "tlbfa1.page_write": {
        "requirement": "REQ-PAGE-WRITE",
        "checkpoint": "CK-PAGE-WRITE",
        "basis": "inferred",
        "scenarios": ("S-PAGE-WRITE-SUPER", "S-PAGE-WRITE-4K"),
        "matrix_units": (
            "M-PAGE-WRITE-SUPER-VALIDIDX",
            "M-PAGE-WRITE-PTEIDX",
            "M-PAGE-WRITE-4K",
        ),
        "sampling_condition": "合法写口写入 level!=0/n=1/4KiB 项后隔拍同页子页查询响应；仅记录 RTL 特征化观察",
        "comparison_location": "矩阵单元为 gap，无独立 oracle；待上游超页写入文档后定义 expected 与比较（M-PAGE-WRITE-*）",
    },
    "tlbfa1.clear": {
        "requirement": "REQ-CLEAR",
        "checkpoint": "CK-CLEAR",
        "basis": "confirmed",
        "scenarios": ("S-CLEAR-FENCE", "S-CLEAR-SAMECYCLE", "S-CLEAR-REWRITE"),
        "matrix_units": (
            "M-CLEAR-PRE-HIT",
            "M-CLEAR-POST-MISS",
            "M-CLEAR-SAMECYCLE-OLD",
            "M-CLEAR-AFTER-NEW",
            "M-CLEAR-REWRITE-HIT",
        ),
        "sampling_condition": "普通全局 sfence 前/同拍/沿后/重写查询的下一拍响应；fence 与写不同拍",
        "comparison_location": "S-CLEAR-* 的独立全局冲刷模型按请求拍历史比较 hit 与字段（M-CLEAR-*）",
    },
    "tlbfa1.collision": {
        "requirement": "REQ-COLLISION",
        "checkpoint": "CK-COLLISION",
        "basis": "confirmed",
        "scenarios": ("S-COLLISION-SAMEWAY", "S-COLLISION-DIFFWAY", "S-COLLISION-CROSSLANE"),
        "matrix_units": (
            "M-COLLISION-OLD-EXCLUDED",
            "M-COLLISION-NO-BYPASS",
            "M-COLLISION-NEXT-NEW",
            "M-COLLISION-NEXT-OLD",
            "M-COLLISION-DIFFWAY",
            "M-COLLISION-CROSSLANE",
        ),
        "sampling_condition": "同拍写目标路排除与无旁路：同拍请求下一拍响应及后续独立查询拍响应",
        "comparison_location": "S-COLLISION-* 的独立同拍写排除/无旁路模型比较 hit 与字段（M-COLLISION-*）",
    },
    "tlbfa1.way": {
        "requirement": "REQ-WAY",
        "checkpoint": "CK-WAY",
        "basis": "confirmed",
        "scenarios": ("S-WAY-ENCODE", "S-WAY-DOUBLE"),
        "matrix_units": (
            "M-WAY0-TOUCH",
            "M-WAY47-TOUCH",
            "M-WAY-TOUCH-ALLANES",
            "M-WAY-DOUBLE-NO-VALID",
            "M-WAY-REWRITE-RECOVERY",
        ),
        "sampling_condition": "写后至少隔一拍的无写请求拍下一拍响应；touch_way 仅在 touch_valid=1 时采样",
        "comparison_location": "S-WAY-* 的独立 way 身份/多命中抑制模型比较 hit、io_multiHit 与 touch valid/bits（M-WAY-*）",
    },
    "tlbfa1.s2match": {
        "requirement": "REQ-S2MATCH",
        "checkpoint": "CK-S2MATCH",
        "basis": "inferred",
        "scenarios": ("S-S2MATCH-MODE", "S-S2MATCH-PTEIDX-SUPER"),
        "matrix_units": (
            "M-S2MATCH-MODE",
            "M-S2MATCH-ASID-SOURCE",
            "M-S2MATCH-VMID",
            "M-S2MATCH-PTEIDX",
        ),
        "sampling_condition": "s2xlate 0/1/2/3 合法写入并隔拍查询的下一拍响应；仅记录 RTL 特征化观察",
        "comparison_location": "矩阵单元为 gap，缺上游设计文档；当前仅记录观察（M-S2MATCH-*）",
    },
    "tlbfa1.s2fields": {
        "requirement": "REQ-S2FIELDS",
        "checkpoint": "CK-S2FIELDS",
        "basis": "inferred",
        "scenarios": ("S-S2FIELDS-WRITE-READ",),
        "matrix_units": (
            "M-S2FIELDS-MODE-S1S2",
            "M-S2FIELDS-RESP-MAP",
            "M-S2FIELDS-LANE3-OBS",
        ),
        "sampling_condition": "s1/s2 哨兵写入后隔拍匹配模式查询响应；读口 3 按 OBS-RESP3 仅观察已导出 stage0 字段",
        "comparison_location": "矩阵单元为 gap，缺上游双阶段字段语义；当前仅记录观察与 OBS-RESP3 限缩（M-S2FIELDS-*）",
    },
    "tlbfa1.prefetch": {
        "requirement": "REQ-PREFETCH",
        "checkpoint": "CK-PREF",
        "basis": "inferred",
        "scenarios": ("S-PREF-REJECT", "S-PREF-CLEAR"),
        "matrix_units": (
            "M-PREF-REJECT-REQ",
            "M-PREF-PREF-REQ",
            "M-PREF-CLEAR-MASK",
            "M-PREF-CLEAR-CONTROL",
        ),
        "sampling_condition": "fromHwPrefetch 写入、非预取/预取请求及 pfClear/pfRefresh_enable 组合的响应与重查拍",
        "comparison_location": "矩阵单元为 gap，缺上游预取/刷新合同；当前仅记录观察（M-PREF-*）",
    },
    "tlbfa1.multihit": {
        "requirement": "REQ-MULTIHIT",
        "checkpoint": "CK-MULTIHIT",
        "basis": "inferred",
        "scenarios": ("S-MULTIHIT-DOUBLE", "S-MULTIHIT-CROSSLANE"),
        "matrix_units": (
            "M-MULTIHIT-HIT-SUPPRESS",
            "M-MULTIHIT-CLEAR-RECOVER",
            "M-MULTIHIT-CROSSLANE",
            "M-MULTIHIT-OBS-ATTRIB",
        ),
        "sampling_condition": "双路重复标签与多读口并发请求的响应拍；io_multiHit 仅 1 位汇总，归因受 OBS-MULTIHIT 限缩",
        "comparison_location": "矩阵单元为 gap，缺上游多命中归因/清除合同；当前仅记录观察（M-MULTIHIT-*）",
    },
    "tlbfa1.touch": {
        "requirement": "REQ-TOUCH",
        "checkpoint": "CK-TOUCH",
        "basis": "inferred",
        "scenarios": ("S-TOUCH-WRITE", "S-TOUCH-SAMECYCLE"),
        "matrix_units": (
            "M-TOUCH-WRITE-VALID",
            "M-TOUCH-SAMECYCLE-PRIORITY",
            "M-TOUCH-VALID-READ",
        ),
        "sampling_condition": "合法写后下一拍、写后回落拍及同拍写+读命中响应拍；touch_way 仅在 touch_valid=1 时采样",
        "comparison_location": "矩阵单元为 gap，缺上游 touch_ways 协议/优先级；当前仅记录观察（M-TOUCH-*）",
    },
}


def _lane(lane: int) -> str:
    if lane not in (0, 1, 2, 3):
        raise ValueError(f"illegal read lane: {lane}")
    return f"lane{lane}"


def sample_cold(lane: int, pattern: str, cycle_kind: str) -> None:
    """空表查询采样：pattern ∈ {perlane, all4}，cycle_kind ∈ {request, bubble}。"""
    COLD.sample({"lane": _lane(lane), "pattern": pattern, "cycle_kind": cycle_kind})


def sample_response_timing(lane: int, phase: str) -> None:
    """响应时序采样：phase ∈ {request_response, bubble_after_request}。"""
    RESPONSE.sample({"lane": _lane(lane), "phase": phase})


def sample_reset(lane: int, phase: str) -> None:
    """复位覆盖采样：phase ∈ {pre_reset_hit, after_reset_miss, rewrite_hit, rewrite_old_miss}。"""
    RESET.sample({"lane": _lane(lane), "phase": phase})


def sample_sector(
    lane: int,
    subpage: int,
    valididx_bitmap: str,
    select_result: str,
    query_kind: str,
) -> None:
    """4 KiB 子页覆盖采样：subpage 0..7，bitmap ∈ {bit2_only, bits_0_5_7}。"""
    if subpage not in range(8):
        raise ValueError(f"illegal subpage: {subpage}")
    SECTOR.sample(
        {
            "lane": _lane(lane),
            "subpage": f"sub{subpage}",
            "valididx_bitmap": valididx_bitmap,
            "select_result": select_result,
            "query_kind": query_kind,
        }
    )


def sample_id(
    lane: int,
    mode: str,
    global_entry: str,
    asid_relation: str,
    vmid_relation: str,
    id_case: str,
) -> None:
    """标识覆盖采样：mode ∈ {mode0, mode1}，id_case 取 CK-ID 场景步骤名。"""
    IDENTITY.sample(
        {
            "lane": _lane(lane),
            "mode": mode,
            "global_entry": global_entry,
            "asid_relation": asid_relation,
            "vmid_relation": vmid_relation,
            "id_case": id_case,
        }
    )


def sample_page(lane: int, level: str, boundary: str, page_result: str) -> None:
    """大页/N 覆盖采样：level ∈ {level1, level2, level3, n1}，page_result ∈ {hit, miss}。"""
    PAGE.sample(
        {
            "lane": _lane(lane),
            "level": level,
            "boundary": boundary,
            "page_result": page_result,
        }
    )


def sample_page_write(
    lane: int,
    write_kind: str,
    valididx_input: str,
    post_write_result: str,
) -> None:
    """超页写入特征化采样：write_kind ∈ {super_level1, super_level2, super_level3, n1, leaf4k}。"""
    PAGE_WRITE.sample(
        {
            "lane": _lane(lane),
            "write_kind": write_kind,
            "valididx_input": valididx_input,
            "post_write_result": post_write_result,
        }
    )


def sample_clear(lane: int, clear_case: str, fence_kind: str = "global_normal") -> None:
    """冲刷覆盖采样：clear_case 取 CK-CLEAR 场景步骤名。"""
    CLEAR.sample(
        {
            "lane": _lane(lane),
            "clear_case": clear_case,
            "fence_kind": fence_kind,
        }
    )


def sample_collision(
    lane: int,
    collision_case: str,
    write_relation: str,
) -> None:
    """同拍读写覆盖采样：collision_case 取 CK-COLLISION 场景步骤名。"""
    COLLISION.sample(
        {
            "lane": _lane(lane),
            "collision_case": collision_case,
            "write_relation": write_relation,
        }
    )


def sample_way(
    lane: int,
    way_case: str,
    touch_way: str,
    multi_hit: str,
    touch_valid: str,
) -> None:
    """way 覆盖采样：way_case 取 CK-WAY 场景步骤名，multi_hit/touch_valid 为 "0"/"1"。"""
    WAY.sample(
        {
            "lane": _lane(lane),
            "way_case": way_case,
            "touch_way": touch_way,
            "multi_hit": multi_hit,
            "touch_valid": touch_valid,
        }
    )


def sample_s2match(
    lane: int,
    s2xlate_mode: str,
    match_case: str,
    hit: str,
) -> None:
    """s2xlate 匹配特征化采样：s2xlate_mode ∈ {mode0..mode3}，hit ∈ {hit, miss}。"""
    S2MATCH.sample(
        {
            "lane": _lane(lane),
            "s2xlate_mode": s2xlate_mode,
            "match_case": match_case,
            "hit": hit,
        }
    )


def sample_s2fields(
    read_lane: int,
    write_mode: str,
    field_source_family: str,
    stage1_observable: str,
) -> None:
    """双阶段字段特征化采样：write_mode ∈ {mode0..mode3}，read_lane 0..3。"""
    S2FIELDS.sample(
        {
            "read_lane": _lane(read_lane),
            "write_mode": write_mode,
            "field_source_family": field_source_family,
            "stage1_observable": stage1_observable,
        }
    )


def sample_prefetch(
    lane: int,
    prefetch_case: str,
    entry_from_hw_prefetch: str,
    req_from_hw_prefetch: str,
    pf_clear: str,
    pf_refresh_enable: str,
) -> None:
    """预取特征化采样：控制位取 "0"/"1"，prefetch_case 取 CK-PREF 场景步骤名。"""
    PREFETCH.sample(
        {
            "lane": _lane(lane),
            "prefetch_case": prefetch_case,
            "entry_from_hw_prefetch": entry_from_hw_prefetch,
            "req_from_hw_prefetch": req_from_hw_prefetch,
            "pf_clear": pf_clear,
            "pf_refresh_enable": pf_refresh_enable,
        }
    )


def sample_multihit(
    lane: int,
    multihit_case: str,
    io_multi_hit: str,
    hit: str,
) -> None:
    """多命中特征化采样：io_multi_hit ∈ {"0","1"}，hit ∈ {hit, miss}。"""
    MULTIHIT.sample(
        {
            "lane": _lane(lane),
            "multihit_case": multihit_case,
            "io_multi_hit": io_multi_hit,
            "hit": hit,
        }
    )


def sample_touch(
    lane: int,
    touch_case: str,
    touch_valid: str,
    touch_way: str,
) -> None:
    """触摸特征化采样：touch_valid ∈ {"0","1"}，touch_way ∈ {way0, way47, way_other}。"""
    TOUCH.sample(
        {
            "lane": _lane(lane),
            "touch_case": touch_case,
            "touch_valid": touch_valid,
            "touch_way": touch_way,
        }
    )
