"""Functional coverage model for TLBFA_3 (three read ports, one write port, 48 ways).

Sampling contract
-----------------
Formal groups use manual sampling from the DUT response snapshot.  They are
instantiated at module level with ``capture=True`` and are never sampled at
idle/bubble cycles.  For each read route ``X`` the environment must call the
matching ``sample_*`` entry only for the rising edge whose immediately previous
cycle had ``io_r_req_X_valid=1`` (the valid response beat).  The environment
first captures the actual DUT snapshot and the observation classifications,
records the actual bins here, and only then runs any assertion or comparison
that may abort the test.  Expected values never substitute for the actual
DUT measurement.

The 8 formal groups map one-to-one to the active checkpoints
CK-COLD, CK-SECTOR, CK-ID, CK-PAGE, CK-CLEAR, CK-COLLISION, CK-WAY and CK-RESP.
All of them use the default goal of 100.  The nine deferred checkpoints
(CK-COLD-TIMING, CK-SECTOR-BITS, CK-ID-DETAIL, CK-PAGE-DETAIL, CK-CLEAR-DETAIL,
CK-COLLISION-DETAIL, CK-WAY-DETAIL, CK-RESP-DETAIL, CK-HWPREFETCH) are kept as
``capture=False`` diagnostic probes: they record local observations without
requiring a formal hit until their independent design basis is confirmed.
"""

from toffee import Bin, CoverGroupDef, CoverPointDef, CrossDef, Iff


COLD_COVERAGE_DEF = CoverGroupDef(
    "tlbfa_3.cold_empty",
    (
        CoverPointDef(
            "route_mode",
            {
                "route0": Bin.values("route0"),
                "route1": Bin.values("route1"),
                "route2": Bin.values("route2"),
                "all_three_concurrent": Bin.values("all_three_concurrent"),
            },
            description="[CK-COLD] FG-COLD/FC-COLD: 复位空表查询的读口参与方式（逐路或三路并发）",
        ),
        CoverPointDef(
            "outcome",
            {
                "miss": Bin.values("miss"),
                "hit_ignored": Bin.ignore(Bin.values("hit")),
            },
            description="[CK-COLD] FG-COLD/FC-COLD: 有效响应拍实测 hit=0（空表应 miss，hit 违例不进入目标分母）",
        ),
    ),
    (
        CrossDef(
            "route_mode_x_outcome",
            ("route_mode", "outcome"),
            description="[CK-COLD] FG-COLD/FC-COLD: 逐路与三路并发空表查询均观察到 miss",
        ),
    ),
    iff=Iff.equals("valid_response", True),
    goal=100.0,
    description="FG-COLD/CK-COLD 空表查询覆盖：采样来源为上一拍 req_valid=1 的下一拍实际响应 hit。",
)
cold_coverage = COLD_COVERAGE_DEF.instantiate("tlbfa_3.cold_empty")


SECTOR_COVERAGE_DEF = CoverGroupDef(
    "tlbfa_3.sector_subpage",
    (
        CoverPointDef(
            "subpage",
            {
                "subpage_0": Bin.values(0),
                "subpage_1": Bin.values(1),
                "subpage_2": Bin.values(2),
                "subpage_3": Bin.values(3),
                "subpage_4": Bin.values(4),
                "subpage_5": Bin.values(5),
                "subpage_6": Bin.values(6),
                "subpage_7": Bin.values(7),
            },
            description="[CK-SECTOR] FG-SECTOR/FC-SECTOR: 查询 VPN 低 3 位索引的 8 个子页",
        ),
        CoverPointDef(
            "sector_case",
            {
                "selected_subpage": Bin.values("selected_subpage"),
                "unselected_subpage": Bin.values("unselected_subpage"),
                "other_vpn": Bin.values("other_vpn"),
            },
            description="[CK-SECTOR] FG-SECTOR/FC-SECTOR: 查询 VPN 相对写入项 valididx/页标签的分类",
        ),
        CoverPointDef(
            "read_route",
            {
                "route0": Bin.values(0),
                "route1": Bin.values(1),
                "route2": Bin.values(2),
            },
            description="[CK-SECTOR] FG-SECTOR/FC-SECTOR: 有效响应来自哪个读口（轮转全部读路）",
        ),
        CoverPointDef(
            "traffic_pattern",
            {
                "single_route": Bin.values("single_route"),
                "same_page_concurrent": Bin.values("same_page_concurrent"),
                "cross_page_concurrent": Bin.values("cross_page_concurrent"),
            },
            description="[CK-SECTOR] FG-SECTOR/FC-SECTOR: 单路、同页并发与异页并发激励形态",
        ),
        CoverPointDef(
            "outcome",
            {
                "hit": Bin.values("hit"),
                "miss": Bin.values("miss"),
            },
            description="[CK-SECTOR] FG-SECTOR/FC-SECTOR: 实测 hit 结果",
        ),
    ),
    (
        CrossDef(
            "case_x_outcome",
            ("sector_case", "outcome"),
            include=(
                ("selected_subpage", "hit"),
                ("unselected_subpage", "miss"),
                ("other_vpn", "miss"),
            ),
            description="[CK-SECTOR] FG-SECTOR/FC-SECTOR: 选中子页命中，未选中子页与其他 VPN 不命中",
        ),
    ),
    iff=Iff.equals("valid_response", True),
    goal=100.0,
    description="FG-SECTOR/CK-SECTOR 子页粒度覆盖：采样来源为有效响应拍的 hit、读口与请求 VPN 分类。",
)
sector_coverage = SECTOR_COVERAGE_DEF.instantiate("tlbfa_3.sector_subpage")


IDENTITY_COVERAGE_DEF = CoverGroupDef(
    "tlbfa_3.identity_match",
    (
        CoverPointDef(
            "entry_scope",
            {
                "non_global": Bin.values("non_global"),
                "global": Bin.values("global"),
            },
            description="[CK-ID] FG-ID/FC-ID: 条目全局范围（非全局或全局豁免 ASID）",
        ),
        CoverPointDef(
            "identity_field",
            {
                "asid": Bin.values("asid"),
                "vmid": Bin.values("vmid"),
            },
            description="[CK-ID] FG-ID/FC-ID: 单字段改变时核对的身份字段（ASID 或 VMID）",
        ),
        CoverPointDef(
            "control_phase",
            {
                "baseline_match": Bin.values("baseline_match"),
                "single_field_mismatch": Bin.values("single_field_mismatch"),
                "recovered_match": Bin.values("recovered_match"),
                "global_asid_exempt": Bin.values("global_asid_exempt"),
            },
            description="[CK-ID] FG-ID/FC-ID: 基线匹配、单字段失配、恢复匹配、全局 ASID 豁免四类控制相位",
        ),
        CoverPointDef(
            "outcome",
            {
                "hit": Bin.values("hit"),
                "miss": Bin.values("miss"),
            },
            description="[CK-ID] FG-ID/FC-ID: 实测 hit 结果",
        ),
    ),
    (
        CrossDef(
            "scope_x_identity_field",
            ("entry_scope", "identity_field"),
            description="[CK-ID] FG-ID/FC-ID: 全局/非全局 × ASID/VMID 组合",
        ),
        CrossDef(
            "field_x_phase",
            ("identity_field", "control_phase"),
            include=(
                ("asid", "baseline_match"),
                ("asid", "single_field_mismatch"),
                ("asid", "recovered_match"),
                ("asid", "global_asid_exempt"),
                ("vmid", "baseline_match"),
                ("vmid", "single_field_mismatch"),
                ("vmid", "recovered_match"),
            ),
            description="[CK-ID] FG-ID/FC-ID: ASID/VMID 匹配、单字段失配、恢复匹配与全局 ASID 豁免",
        ),
        CrossDef(
            "scope_x_outcome",
            ("entry_scope", "outcome"),
            description="[CK-ID] FG-ID/FC-ID: 全局/非全局命中与失配结果",
        ),
    ),
    iff=Iff.equals("valid_response", True),
    goal=100.0,
    description="FG-ID/CK-ID 身份匹配覆盖：采样来源为有效响应拍的 hit、条目范围与身份控制相位。",
)
identity_coverage = IDENTITY_COVERAGE_DEF.instantiate("tlbfa_3.identity_match")


PAGE_COVERAGE_DEF = CoverGroupDef(
    "tlbfa_3.page_alignment",
    (
        CoverPointDef(
            "page_kind",
            {
                "level1": Bin.values("level1"),
                "level2": Bin.values("level2"),
                "level3": Bin.values("level3"),
                "n1_level0": Bin.values("n1_level0"),
            },
            description="[CK-PAGE] FG-PAGE/FC-PAGE: level 1/2/3 大页与 N=1 零级项",
        ),
        CoverPointDef(
            "boundary",
            {
                "inside": Bin.values("inside"),
                "outside": Bin.values("outside"),
                "last_page": Bin.values("last_page"),
                "adjacent_page": Bin.values("adjacent_page"),
            },
            description="[CK-PAGE] FG-PAGE/FC-PAGE: 页内、边界外、末页与相邻页边界位置",
        ),
        CoverPointDef(
            "outcome",
            {
                "hit": Bin.values("hit"),
                "miss": Bin.values("miss"),
            },
            description="[CK-PAGE] FG-PAGE/FC-PAGE: 实测 hit 结果",
        ),
    ),
    (
        CrossDef(
            "page_kind_x_outcome",
            ("page_kind", "outcome"),
            description="[CK-PAGE] FG-PAGE/FC-PAGE: 四级/N=1 命中与边界外失配",
        ),
    ),
    iff=Iff.equals("valid_response", True),
    goal=100.0,
    description="FG-PAGE/CK-PAGE 大页对齐覆盖：采样来源为有效响应拍的 hit、页类型与边界分类。",
)
page_coverage = PAGE_COVERAGE_DEF.instantiate("tlbfa_3.page_alignment")


CLEAR_COVERAGE_DEF = CoverGroupDef(
    "tlbfa_3.sfence_clear",
    (
        CoverPointDef(
            "clear_event",
            {
                "pre_hit": Bin.values("pre_hit"),
                "after_sfence_miss": Bin.values("after_sfence_miss"),
                "same_cycle_read": Bin.values("same_cycle_read"),
                "rewrite_after_reset_hit": Bin.values("rewrite_after_reset_hit"),
                "no_fence_control_hit": Bin.values("no_fence_control_hit"),
            },
            description="[CK-CLEAR] FG-CLEAR/FC-CLEAR: 清除前的命中、fence 后失配、同拍旧读、复位重写恢复与无 fence 对照",
        ),
        CoverPointDef(
            "sfence_profile",
            {
                "ordinary_global": Bin.values("ordinary_global"),
                "no_sfence": Bin.values("no_sfence"),
            },
            description="[CK-CLEAR] FG-CLEAR/FC-CLEAR: 本拍是否施加普通全局 sfence（rs1=rs2=1,hv=hg=0）",
        ),
        CoverPointDef(
            "outcome",
            {
                "hit": Bin.values("hit"),
                "miss": Bin.values("miss"),
            },
            description="[CK-CLEAR] FG-CLEAR/FC-CLEAR: 实测 hit 结果",
        ),
    ),
    (
        CrossDef(
            "event_x_outcome",
            ("clear_event", "outcome"),
            include=(
                ("pre_hit", "hit"),
                ("after_sfence_miss", "miss"),
                ("same_cycle_read", "hit"),
                ("rewrite_after_reset_hit", "hit"),
                ("no_fence_control_hit", "hit"),
            ),
            description="[CK-CLEAR] FG-CLEAR/FC-CLEAR: 普通全局 sfence 前后、同拍旧读、复位重写与无 fence 对照的结果",
        ),
    ),
    iff=Iff.equals("valid_response", True),
    goal=100.0,
    description="FG-CLEAR/CK-CLEAR sfence 清除覆盖：采样来源为各有效响应拍的 hit 与 fence 相位分类。",
)
clear_coverage = CLEAR_COVERAGE_DEF.instantiate("tlbfa_3.sfence_clear")


COLLISION_COVERAGE_DEF = CoverGroupDef(
    "tlbfa_3.write_read_collision",
    (
        CoverPointDef(
            "collision_event",
            {
                "same_way_old_excluded": Bin.values("same_way_old_excluded"),
                "same_way_new_not_bypassed": Bin.values("same_way_new_not_bypassed"),
                "next_read_new_value": Bin.values("next_read_new_value"),
                "different_way_unaffected": Bin.values("different_way_unaffected"),
                "cross_route_unaffected": Bin.values("cross_route_unaffected"),
            },
            description="[CK-COLLISION] FG-COLLISION/FC-COLLISION: 同路屏蔽、不旁路、下次读见新值、异路与跨路无串扰",
        ),
        CoverPointDef(
            "way_relation",
            {
                "same_way": Bin.values("same_way"),
                "different_way": Bin.values("different_way"),
                "cross_route": Bin.values("cross_route"),
            },
            description="[CK-COLLISION] FG-COLLISION/FC-COLLISION: 同拍读写与目标路关系",
        ),
        CoverPointDef(
            "read_route",
            {
                "route0": Bin.values(0),
                "route1": Bin.values(1),
                "route2": Bin.values(2),
            },
            description="[CK-COLLISION] FG-COLLISION/FC-COLLISION: 有效响应来自哪个读口（跨路覆盖全部读口）",
        ),
        CoverPointDef(
            "control_kind",
            {
                "normal": Bin.values("normal"),
                "single_field_negative_control": Bin.values("single_field_negative_control"),
            },
            description="[CK-COLLISION] FG-COLLISION/FC-COLLISION: 只改写入路或同拍读目标的单字段负对照",
        ),
        CoverPointDef(
            "outcome",
            {
                "hit": Bin.values("hit"),
                "miss": Bin.values("miss"),
            },
            description="[CK-COLLISION] FG-COLLISION/FC-COLLISION: 实测 hit 结果",
        ),
    ),
    (
        CrossDef(
            "event_x_outcome",
            ("collision_event", "outcome"),
            include=(
                ("same_way_old_excluded", "miss"),
                ("same_way_new_not_bypassed", "miss"),
                ("next_read_new_value", "hit"),
                ("different_way_unaffected", "hit"),
                ("cross_route_unaffected", "hit"),
            ),
            description="[CK-COLLISION] FG-COLLISION/FC-COLLISION: 同路屏蔽/不旁路为 miss，下次读新值/异路/跨路为 hit",
        ),
    ),
    iff=Iff.equals("valid_response", True),
    goal=100.0,
    description="FG-COLLISION/CK-COLLISION 同拍读写覆盖：采样来源为各有效响应拍 hit、读写路关系与负对照分类。",
)
collision_coverage = COLLISION_COVERAGE_DEF.instantiate("tlbfa_3.write_read_collision")


WAY_COVERAGE_DEF = CoverGroupDef(
    "tlbfa_3.way_multihit",
    (
        CoverPointDef(
            "way_class",
            {
                "way0": Bin.values("way0"),
                "way47": Bin.values("way47"),
                "multiple_ways": Bin.values("multiple_ways"),
            },
            description="[CK-WAY] FG-WAY/FC-WAY: 首末 way 0/47 单命中与重复标签多路命中",
        ),
        CoverPointDef(
            "hit_kind",
            {
                "single_hit": Bin.values("single_hit"),
                "double_hit": Bin.values("double_hit"),
            },
            description="[CK-WAY] FG-WAY/FC-WAY: 单命中与重复标签双命中",
        ),
        CoverPointDef(
            "touch_way",
            {
                "way0": Bin.values("way0"),
                "way47": Bin.values("way47"),
                "no_touch_ignored": Bin.ignore(Bin.values("no_touch")),
                "other_ignored": Bin.ignore(Bin.values("other")),
            },
            description="[CK-WAY] FG-WAY/FC-WAY: 单命中 touch_ways 报告的首末 way（双命中 touch 拍位未确认，不进入目标分母）",
        ),
        CoverPointDef(
            "multi_hit",
            {
                "clear": Bin.values("clear"),
                "asserted": Bin.values("asserted"),
            },
            description="[CK-WAY] FG-WAY/FC-WAY: io_multiHit 反馈标志",
        ),
        CoverPointDef(
            "outcome",
            {
                "hit": Bin.values("hit"),
                "miss": Bin.values("miss"),
            },
            description="[CK-WAY] FG-WAY/FC-WAY: 实测 hit 结果（双命中不得任选一路返回有效翻译）",
        ),
        CoverPointDef(
            "control_kind",
            {
                "normal": Bin.values("normal"),
                "write_way_changed": Bin.values("write_way_changed"),
            },
            description="[CK-WAY] FG-WAY/FC-WAY: 只改写入 wayIdx 的单字段负对照",
        ),
    ),
    (
        CrossDef(
            "hit_kind_x_way_class",
            ("hit_kind", "way_class"),
            include=(
                ("single_hit", "way0"),
                ("single_hit", "way47"),
                ("double_hit", "multiple_ways"),
            ),
            description="[CK-WAY] FG-WAY/FC-WAY: 首末 way 单命中与多路双命中",
        ),
        CrossDef(
            "hit_kind_x_outcome",
            ("hit_kind", "outcome"),
            include=(
                ("single_hit", "hit"),
                ("double_hit", "miss"),
            ),
            description="[CK-WAY] FG-WAY/FC-WAY: 单命中返回有效翻译，双命中不得任选一路返回有效翻译",
        ),
        CrossDef(
            "hit_kind_x_touch_way",
            ("hit_kind", "touch_way"),
            include=(
                ("single_hit", "way0"),
                ("single_hit", "way47"),
            ),
            description="[CK-WAY] FG-WAY/FC-WAY: 单命中 touch 报告对应 way 0/47",
        ),
    ),
    iff=Iff.equals("valid_response", True),
    goal=100.0,
    description="FG-WAY/CK-WAY way 与多命中覆盖：采样来源为有效响应拍的 hit、touch、io_multiHit 与 way 分类。",
)
way_coverage = WAY_COVERAGE_DEF.instantiate("tlbfa_3.way_multihit")


RESPONSE_COVERAGE_DEF = CoverGroupDef(
    "tlbfa_3.response_fields",
    (
        CoverPointDef(
            "entry_scope",
            {
                "s1": Bin.values("s1"),
                "s2": Bin.values("s2"),
            },
            description="[CK-RESP] FG-RESP/FC-RESP: s1 翻译/权限字段与 s2 g_* 字段",
        ),
        CoverPointDef(
            "read_route",
            {
                "route0": Bin.values(0),
                "route1": Bin.values(1),
                "route2": Bin.values(2),
            },
            description="[CK-RESP] FG-RESP/FC-RESP: 三路读响应逐路比对",
        ),
        CoverPointDef(
            "verification_kind",
            {
                "positive": Bin.values("positive"),
                "single_field_negative_control": Bin.values("single_field_negative_control"),
            },
            description="[CK-RESP] FG-RESP/FC-RESP: 正例与只改一个权限或 pbmt 字段的负对照",
        ),
        CoverPointDef(
            "field_family",
            {
                "ppn": Bin.values("ppn"),
                "s1_pbmt": Bin.values("s1_pbmt"),
                "s1_perm": Bin.values("s1_perm"),
                "s2_g_pbmt": Bin.values("s2_g_pbmt"),
                "s2_g_perm": Bin.values("s2_g_perm"),
            },
            description="[CK-RESP] FG-RESP/FC-RESP: 响应翻译与权限字段家族",
        ),
        CoverPointDef(
            "outcome",
            {
                "hit": Bin.values("hit"),
                "miss_ignored": Bin.ignore(Bin.values("miss")),
            },
            description="[CK-RESP] FG-RESP/FC-RESP: 命中响应的实际 hit=1 快照（失配不计入响应字段比较）",
        ),
    ),
    (
        CrossDef(
            "scope_x_route",
            ("entry_scope", "read_route"),
            description="[CK-RESP] FG-RESP/FC-RESP: s1/s2 命中响应逐读路比对",
        ),
        CrossDef(
            "scope_x_field_family",
            ("entry_scope", "field_family"),
            include=(
                ("s1", "ppn"),
                ("s1", "s1_pbmt"),
                ("s1", "s1_perm"),
                ("s2", "ppn"),
                ("s2", "s2_g_pbmt"),
                ("s2", "s2_g_perm"),
            ),
            description="[CK-RESP] FG-RESP/FC-RESP: s1 的 ppn/pbmt/perm 与 s2 的 ppn/g_pbmt/g_perm 均有实际比较",
        ),
        CrossDef(
            "scope_x_verification_kind",
            ("entry_scope", "verification_kind"),
            description="[CK-RESP] FG-RESP/FC-RESP: s1/s2 正例与单字段负对照",
        ),
    ),
    iff=Iff.equals("valid_response", True),
    goal=100.0,
    description="FG-RESP/CK-RESP 响应字段覆盖：采样来源为有效响应拍实际捕获的响应字段与逐路比对分类。",
)
response_coverage = RESPONSE_COVERAGE_DEF.instantiate("tlbfa_3.response_fields")


COLD_TIMING_COVERAGE_DEF = CoverGroupDef(
    "tlbfa_3.cold_timing_diag",
    (
        CoverPointDef(
            "timing_probe",
            {
                "bubble_after_reset": Bin.values("bubble_after_reset"),
                "first_valid_after_bubble": Bin.values("first_valid_after_bubble"),
            },
            description="[CK-COLD-TIMING] FG-COLD/FC-COLD-TIMING: 流水寄存器未复位时的空泡与首个有效响应诊断（inferred）",
        ),
    ),
    description="CK-COLD-TIMING 辅助诊断组；capture=False，不作为正式目标，确认前只记录观察。",
)
cold_timing_coverage = COLD_TIMING_COVERAGE_DEF.instantiate(
    "tlbfa_3.cold_timing_diag", capture=False
)


SECTOR_BITS_COVERAGE_DEF = CoverGroupDef(
    "tlbfa_3.sector_bits_diag",
    (
        CoverPointDef(
            "bit_probe",
            {
                "tag_bit_changed": Bin.values("tag_bit_changed"),
                "vpn_bit_changed": Bin.values("vpn_bit_changed"),
                "valididx_bit_changed": Bin.values("valididx_bit_changed"),
            },
            description="[CK-SECTOR-BITS] FG-SECTOR/FC-SECTOR-BITS: tag/vpn/valididx 位域与单比特变化诊断（inferred）",
        ),
    ),
    description="CK-SECTOR-BITS 辅助诊断组；capture=False，确认位域规则前不要求命中。",
)
sector_bits_coverage = SECTOR_BITS_COVERAGE_DEF.instantiate(
    "tlbfa_3.sector_bits_diag", capture=False
)


IDENTITY_DETAIL_COVERAGE_DEF = CoverGroupDef(
    "tlbfa_3.identity_mode_diag",
    (
        CoverPointDef(
            "mode_probe",
            {
                "s2xlate_0": Bin.values("s2xlate_0"),
                "s2xlate_1": Bin.values("s2xlate_1"),
                "s2xlate_2": Bin.values("s2xlate_2"),
                "s2xlate_3": Bin.values("s2xlate_3"),
                "pteidx_match_probe": Bin.values("pteidx_match_probe"),
            },
            description="[CK-ID-DETAIL] FG-ID/FC-ID-DETAIL: s2xlate 模式编码与 pteidx 匹配诊断（inferred/OB-PTEIDX）",
        ),
    ),
    description="CK-ID-DETAIL 辅助诊断组；capture=False，模式编码与 pteidx 规则确认前不要求命中。",
)
identity_detail_coverage = IDENTITY_DETAIL_COVERAGE_DEF.instantiate(
    "tlbfa_3.identity_mode_diag", capture=False
)


PAGE_DETAIL_COVERAGE_DEF = CoverGroupDef(
    "tlbfa_3.page_segment_diag",
    (
        CoverPointDef(
            "segment_probe",
            {
                "level1_segment": Bin.values("level1_segment"),
                "level2_segment": Bin.values("level2_segment"),
                "level3_segment": Bin.values("level3_segment"),
                "n1_low4_replace": Bin.values("n1_low4_replace"),
            },
            description="[CK-PAGE-DETAIL] FG-PAGE/FC-PAGE-DETAIL: level 到 VPN/PPN 位段与 N=1 低位替换诊断（inferred）",
        ),
    ),
    description="CK-PAGE-DETAIL 辅助诊断组；capture=False，位段映射确认前不要求命中。",
)
page_detail_coverage = PAGE_DETAIL_COVERAGE_DEF.instantiate(
    "tlbfa_3.page_segment_diag", capture=False
)


CLEAR_DETAIL_COVERAGE_DEF = CoverGroupDef(
    "tlbfa_3.clear_field_diag",
    (
        CoverPointDef(
            "field_probe",
            {
                "rs1_variation": Bin.values("rs1_variation"),
                "rs2_variation": Bin.values("rs2_variation"),
                "hv_hg_variation": Bin.values("hv_hg_variation"),
                "addr_id_variation": Bin.values("addr_id_variation"),
                "fence_virt_variation": Bin.values("fence_virt_variation"),
            },
            description="[CK-CLEAR-DETAIL] FG-CLEAR/FC-CLEAR-DETAIL: sfence 字段匹配范围与同拍顺序诊断（inferred）",
        ),
    ),
    description="CK-CLEAR-DETAIL 辅助诊断组；capture=False，非普通全局 sfence 规则确认前不要求命中。",
)
clear_detail_coverage = CLEAR_DETAIL_COVERAGE_DEF.instantiate(
    "tlbfa_3.clear_field_diag", capture=False
)


COLLISION_DETAIL_COVERAGE_DEF = CoverGroupDef(
    "tlbfa_3.collision_mask_diag",
    (
        CoverPointDef(
            "mask_probe",
            {
                "way0_mask": Bin.values("way0_mask"),
                "way47_mask": Bin.values("way47_mask"),
                "mid_way_mask": Bin.values("mid_way_mask"),
                "out_of_range_wayidx": Bin.values("out_of_range_wayidx"),
            },
            description="[CK-COLLISION-DETAIL] FG-COLLISION/FC-COLLISION-DETAIL: 写屏蔽范围与越界 wayIdx 诊断（inferred）",
        ),
    ),
    description="CK-COLLISION-DETAIL 辅助诊断组；capture=False，屏蔽范围与越界写规则确认前不要求命中。",
)
collision_detail_coverage = COLLISION_DETAIL_COVERAGE_DEF.instantiate(
    "tlbfa_3.collision_mask_diag", capture=False
)


WAY_DETAIL_COVERAGE_DEF = CoverGroupDef(
    "tlbfa_3.way_timing_diag",
    (
        CoverPointDef(
            "way_probe",
            {
                "write_touch_timing": Bin.values("write_touch_timing"),
                "hit_response_touch_timing": Bin.values("hit_response_touch_timing"),
                "multi_hit_set_probe": Bin.values("multi_hit_set_probe"),
                "double_hit_clear_probe": Bin.values("double_hit_clear_probe"),
                "double_hit_requery_probe": Bin.values("double_hit_requery_probe"),
            },
            description="[CK-WAY-DETAIL, CK-WAY] FG-WAY/FC-WAY-DETAIL: touch 精确拍位、多命中路集合与恢复探测（inferred/OB-TOUCH-TIMING/OB-MULTIHIT-SET/OB-MULTIHIT-RECOVER）",
        ),
    ),
    description="CK-WAY-DETAIL 与双命中恢复辅助诊断组；capture=False，时序和恢复条件确认前不要求命中。",
)
way_detail_coverage = WAY_DETAIL_COVERAGE_DEF.instantiate(
    "tlbfa_3.way_timing_diag", capture=False
)


RESPONSE_DETAIL_COVERAGE_DEF = CoverGroupDef(
    "tlbfa_3.response_mapping_diag",
    (
        CoverPointDef(
            "mapping_probe",
            {
                "s1_pbmt_bit": Bin.values("s1_pbmt_bit"),
                "s1_perm_bit": Bin.values("s1_perm_bit"),
                "s2_g_pbmt_bit": Bin.values("s2_g_pbmt_bit"),
                "s2_g_perm_bit": Bin.values("s2_g_perm_bit"),
            },
            description="[CK-RESP-DETAIL] FG-RESP/FC-RESP-DETAIL: s1/s2 权限与 pbmt 到响应端口的逐位映射诊断（inferred）",
        ),
    ),
    description="CK-RESP-DETAIL 辅助诊断组；capture=False，字段映射确认前不要求命中。",
)
response_detail_coverage = RESPONSE_DETAIL_COVERAGE_DEF.instantiate(
    "tlbfa_3.response_mapping_diag", capture=False
)


RESPONSE_PPN_WIDTH_COVERAGE_DEF = CoverGroupDef(
    "tlbfa_3.response_ppn_width_diag",
    (
        CoverPointDef(
            "ppn_width_probe",
            {
                "s1_ppn_high_nonzero": Bin.values("s1_ppn_high_nonzero"),
                "s2_ppn_high_nonzero": Bin.values("s2_ppn_high_nonzero"),
            },
            description="[CK-RESP] FG-RESP/FC-RESP: 写口 PPN 高位观测诊断（OB-PPN-WIDTH，inferred 未证明）",
        ),
    ),
    description="OB-PPN-WIDTH 辅助诊断组；capture=False，TLB_3 消费者合同确认前不要求命中。",
)
response_ppn_width_coverage = RESPONSE_PPN_WIDTH_COVERAGE_DEF.instantiate(
    "tlbfa_3.response_ppn_width_diag", capture=False
)


HWPREFETCH_COVERAGE_DEF = CoverGroupDef(
    "tlbfa_3.hwprefetch_diag",
    (
        CoverPointDef(
            "hwprefetch_probe",
            {
                "from_hw_prefetch_request": Bin.values("from_hw_prefetch_request"),
                "pf_clear_asserted": Bin.values("pf_clear_asserted"),
                "pf_refresh_enable": Bin.values("pf_refresh_enable"),
                "mbmc_bme_cmode": Bin.values("mbmc_bme_cmode"),
                "priv_fence_virt": Bin.values("priv_fence_virt"),
            },
            description="[CK-HWPREFETCH] FG-HWPREFETCH/FC-HWPREFETCH: 硬件预取/清除与特权冲刷端口探测（open，无独立行为条款）",
        ),
    ),
    description="FG-HWPREFETCH 开放残余辅助诊断组；capture=False，规格确认前不构造预期也不要求命中。",
)
hwprefetch_coverage = HWPREFETCH_COVERAGE_DEF.instantiate(
    "tlbfa_3.hwprefetch_diag", capture=False
)


FORMAL_COVERAGE_GROUPS = (
    cold_coverage,
    sector_coverage,
    identity_coverage,
    page_coverage,
    clear_coverage,
    collision_coverage,
    way_coverage,
    response_coverage,
)

DIAGNOSTIC_COVERAGE_GROUPS = (
    cold_timing_coverage,
    sector_bits_coverage,
    identity_detail_coverage,
    page_detail_coverage,
    clear_detail_coverage,
    collision_detail_coverage,
    way_detail_coverage,
    response_detail_coverage,
    response_ppn_width_coverage,
    hwprefetch_coverage,
)


def _checked(value, allowed, field):
    if value not in allowed:
        raise ValueError(f"{field}={value!r} 不在覆盖 bin 中，允许值：{sorted(allowed)}")
    return value


def _outcome(observed_hit):
    return "hit" if int(observed_hit) else "miss"


def sample_cold(*, route_mode, observed_hit, valid_response=True):
    """在上一拍 req_valid=1 的下一拍，用实际 hit 与读口分类采样 CK-COLD。"""
    _checked(route_mode, {"route0", "route1", "route2", "all_three_concurrent"}, "route_mode")
    cold_coverage.sample(
        {
            "valid_response": bool(valid_response),
            "route_mode": route_mode,
            "outcome": _outcome(observed_hit),
        }
    )


def sample_sector(
    *,
    subpage,
    sector_case,
    read_route,
    traffic_pattern,
    observed_hit,
    valid_response=True,
):
    """在有效响应拍用实际 hit、读口、查询子页与并发形态采样 CK-SECTOR。"""
    _checked(int(subpage), set(range(8)), "subpage")
    _checked(sector_case, {"selected_subpage", "unselected_subpage", "other_vpn"}, "sector_case")
    _checked(int(read_route), {0, 1, 2}, "read_route")
    _checked(
        traffic_pattern,
        {"single_route", "same_page_concurrent", "cross_page_concurrent"},
        "traffic_pattern",
    )
    sector_coverage.sample(
        {
            "valid_response": bool(valid_response),
            "subpage": int(subpage),
            "sector_case": sector_case,
            "read_route": int(read_route),
            "traffic_pattern": traffic_pattern,
            "outcome": _outcome(observed_hit),
        }
    )


def sample_identity(
    *,
    entry_scope,
    identity_field,
    control_phase,
    observed_hit,
    valid_response=True,
):
    """在有效响应拍用实际 hit、条目范围与身份控制相位采样 CK-ID。"""
    _checked(entry_scope, {"non_global", "global"}, "entry_scope")
    _checked(identity_field, {"asid", "vmid"}, "identity_field")
    _checked(
        control_phase,
        {"baseline_match", "single_field_mismatch", "recovered_match", "global_asid_exempt"},
        "control_phase",
    )
    identity_coverage.sample(
        {
            "valid_response": bool(valid_response),
            "entry_scope": entry_scope,
            "identity_field": identity_field,
            "control_phase": control_phase,
            "outcome": _outcome(observed_hit),
        }
    )


def sample_page(*, page_kind, boundary, observed_hit, valid_response=True):
    """在有效响应拍用实际 hit、页类型与边界位置采样 CK-PAGE。"""
    _checked(page_kind, {"level1", "level2", "level3", "n1_level0"}, "page_kind")
    _checked(boundary, {"inside", "outside", "last_page", "adjacent_page"}, "boundary")
    page_coverage.sample(
        {
            "valid_response": bool(valid_response),
            "page_kind": page_kind,
            "boundary": boundary,
            "outcome": _outcome(observed_hit),
        }
    )


def sample_clear(*, clear_event, sfence_profile, observed_hit, valid_response=True):
    """在有效响应拍用实际 hit 与 fence 相位分类采样 CK-CLEAR。"""
    _checked(
        clear_event,
        {
            "pre_hit",
            "after_sfence_miss",
            "same_cycle_read",
            "rewrite_after_reset_hit",
            "no_fence_control_hit",
        },
        "clear_event",
    )
    _checked(sfence_profile, {"ordinary_global", "no_sfence"}, "sfence_profile")
    clear_coverage.sample(
        {
            "valid_response": bool(valid_response),
            "clear_event": clear_event,
            "sfence_profile": sfence_profile,
            "outcome": _outcome(observed_hit),
        }
    )


def sample_collision(
    *,
    collision_event,
    way_relation,
    read_route,
    control_kind,
    observed_hit,
    valid_response=True,
):
    """在有效响应拍用实际 hit、读写路关系与负对照分类采样 CK-COLLISION。"""
    _checked(
        collision_event,
        {
            "same_way_old_excluded",
            "same_way_new_not_bypassed",
            "next_read_new_value",
            "different_way_unaffected",
            "cross_route_unaffected",
        },
        "collision_event",
    )
    _checked(way_relation, {"same_way", "different_way", "cross_route"}, "way_relation")
    _checked(int(read_route), {0, 1, 2}, "read_route")
    _checked(
        control_kind,
        {"normal", "single_field_negative_control"},
        "control_kind",
    )
    collision_coverage.sample(
        {
            "valid_response": bool(valid_response),
            "collision_event": collision_event,
            "way_relation": way_relation,
            "read_route": int(read_route),
            "control_kind": control_kind,
            "outcome": _outcome(observed_hit),
        }
    )


def sample_way(
    *,
    way_class,
    hit_kind,
    touch_way,
    multi_hit,
    control_kind="normal",
    observed_hit,
    valid_response=True,
):
    """在有效响应拍用实际 hit、touch、multiHit 与 way 分类采样 CK-WAY。"""
    _checked(way_class, {"way0", "way47", "multiple_ways"}, "way_class")
    _checked(hit_kind, {"single_hit", "double_hit"}, "hit_kind")
    _checked(touch_way, {"way0", "way47", "no_touch", "other"}, "touch_way")
    _checked(multi_hit, {"clear", "asserted"}, "multi_hit")
    _checked(control_kind, {"normal", "write_way_changed"}, "control_kind")
    way_coverage.sample(
        {
            "valid_response": bool(valid_response),
            "way_class": way_class,
            "hit_kind": hit_kind,
            "touch_way": touch_way,
            "multi_hit": multi_hit,
            "control_kind": control_kind,
            "outcome": _outcome(observed_hit),
        }
    )


def sample_response(
    *,
    entry_scope,
    read_route,
    verification_kind,
    field_family,
    observed_hit,
    valid_response=True,
):
    """在有效响应拍用实际响应字段家族分类与逐路结果采样 CK-RESP。"""
    _checked(entry_scope, {"s1", "s2"}, "entry_scope")
    _checked(int(read_route), {0, 1, 2}, "read_route")
    _checked(
        verification_kind,
        {"positive", "single_field_negative_control"},
        "verification_kind",
    )
    _checked(
        field_family,
        {"ppn", "s1_pbmt", "s1_perm", "s2_g_pbmt", "s2_g_perm"},
        "field_family",
    )
    response_coverage.sample(
        {
            "valid_response": bool(valid_response),
            "entry_scope": entry_scope,
            "read_route": int(read_route),
            "verification_kind": verification_kind,
            "field_family": field_family,
            "outcome": _outcome(observed_hit),
        }
    )


def sample_cold_timing_diag(*, timing_probe):
    _checked(
        timing_probe,
        {"bubble_after_reset", "first_valid_after_bubble"},
        "timing_probe",
    )
    cold_timing_coverage.sample({"timing_probe": timing_probe})


def sample_sector_bits_diag(*, bit_probe):
    _checked(
        bit_probe,
        {"tag_bit_changed", "vpn_bit_changed", "valididx_bit_changed"},
        "bit_probe",
    )
    sector_bits_coverage.sample({"bit_probe": bit_probe})


def sample_identity_detail_diag(*, mode_probe):
    _checked(
        mode_probe,
        {"s2xlate_0", "s2xlate_1", "s2xlate_2", "s2xlate_3", "pteidx_match_probe"},
        "mode_probe",
    )
    identity_detail_coverage.sample({"mode_probe": mode_probe})


def sample_page_detail_diag(*, segment_probe):
    _checked(
        segment_probe,
        {"level1_segment", "level2_segment", "level3_segment", "n1_low4_replace"},
        "segment_probe",
    )
    page_detail_coverage.sample({"segment_probe": segment_probe})


def sample_clear_detail_diag(*, field_probe):
    _checked(
        field_probe,
        {
            "rs1_variation",
            "rs2_variation",
            "hv_hg_variation",
            "addr_id_variation",
            "fence_virt_variation",
        },
        "field_probe",
    )
    clear_detail_coverage.sample({"field_probe": field_probe})


def sample_collision_detail_diag(*, mask_probe):
    _checked(
        mask_probe,
        {"way0_mask", "way47_mask", "mid_way_mask", "out_of_range_wayidx"},
        "mask_probe",
    )
    collision_detail_coverage.sample({"mask_probe": mask_probe})


def sample_way_detail_diag(*, way_probe):
    _checked(
        way_probe,
        {
            "write_touch_timing",
            "hit_response_touch_timing",
            "multi_hit_set_probe",
            "double_hit_clear_probe",
            "double_hit_requery_probe",
        },
        "way_probe",
    )
    way_detail_coverage.sample({"way_probe": way_probe})


def sample_response_detail_diag(*, mapping_probe):
    _checked(
        mapping_probe,
        {"s1_pbmt_bit", "s1_perm_bit", "s2_g_pbmt_bit", "s2_g_perm_bit"},
        "mapping_probe",
    )
    response_detail_coverage.sample({"mapping_probe": mapping_probe})


def sample_response_ppn_width_diag(*, ppn_width_probe):
    _checked(
        ppn_width_probe,
        {"s1_ppn_high_nonzero", "s2_ppn_high_nonzero"},
        "ppn_width_probe",
    )
    response_ppn_width_coverage.sample({"ppn_width_probe": ppn_width_probe})


def sample_hwprefetch_diag(*, hwprefetch_probe):
    _checked(
        hwprefetch_probe,
        {
            "from_hw_prefetch_request",
            "pf_clear_asserted",
            "pf_refresh_enable",
            "mbmc_bme_cmode",
            "priv_fence_virt",
        },
        "hwprefetch_probe",
    )
    hwprefetch_coverage.sample({"hwprefetch_probe": hwprefetch_probe})


SAMPLE_ENTRIES = {
    "CK-COLD": sample_cold,
    "CK-SECTOR": sample_sector,
    "CK-ID": sample_identity,
    "CK-PAGE": sample_page,
    "CK-CLEAR": sample_clear,
    "CK-COLLISION": sample_collision,
    "CK-WAY": sample_way,
    "CK-RESP": sample_response,
}

DIAGNOSTIC_SAMPLE_ENTRIES = {
    "CK-COLD-TIMING": sample_cold_timing_diag,
    "CK-SECTOR-BITS": sample_sector_bits_diag,
    "CK-ID-DETAIL": sample_identity_detail_diag,
    "CK-PAGE-DETAIL": sample_page_detail_diag,
    "CK-CLEAR-DETAIL": sample_clear_detail_diag,
    "CK-COLLISION-DETAIL": sample_collision_detail_diag,
    "CK-WAY-DETAIL": sample_way_detail_diag,
    "CK-RESP-DETAIL": sample_response_detail_diag,
    "CK-HWPREFETCH": sample_hwprefetch_diag,
}

COVERAGE_TRACEABILITY = {
    "CK-COLD": {
        "fg": "FG-COLD",
        "fc": "FC-COLD",
        "scenarios": ("S-COLD-EMPTY",),
        "matrix_ids": ("M-COLD-PER-ROUTE", "M-COLD-CONCURRENT", "M-COLD-BUBBLE"),
        "group_definition": "COLD_COVERAGE_DEF",
        "group_instance": "cold_coverage",
        "sampler": "sample_cold",
        "formal": True,
        "sampling_phase": "上一拍 io_r_req_X_valid=1 的下一拍有效响应采样 hit 与读口分类；空泡拍不计入。",
        "note": "M-COLD-BUBBLE 为不消费旧 hit 的负对照，仅比较记录，不作为覆盖 bin。",
    },
    "CK-SECTOR": {
        "fg": "FG-SECTOR",
        "fc": "FC-SECTOR",
        "scenarios": ("S-SECTOR-SUBPAGE",),
        "matrix_ids": (
            "M-SECTOR-SELECTED",
            "M-SECTOR-UNSELECTED",
            "M-SECTOR-ALL8",
            "M-SECTOR-CONCURRENT",
        ),
        "group_definition": "SECTOR_COVERAGE_DEF",
        "group_instance": "sector_coverage",
        "sampler": "sample_sector",
        "formal": True,
        "sampling_phase": "有效响应拍采样 hit、读口、查询子页与同页/异页并发分类。",
        "note": "8 个子页、全部读路、同页与异页并发均来自合法 4KiB 叶项查询。",
    },
    "CK-ID": {
        "fg": "FG-ID",
        "fc": "FC-ID",
        "scenarios": ("S-ID-ASID-VMID",),
        "matrix_ids": (
            "M-ID-ASID-MISMATCH",
            "M-ID-ASID-RECOVER",
            "M-ID-GLOBAL-EXEMPT",
            "M-ID-VMID-MISMATCH",
            "M-ID-VMID-RECOVER",
        ),
        "group_definition": "IDENTITY_COVERAGE_DEF",
        "group_instance": "identity_coverage",
        "sampler": "sample_identity",
        "formal": True,
        "sampling_phase": "有效响应拍采样 hit、条目全局范围、身份字段与控制相位。",
        "note": "全局/非全局 × ASID/VMID 交叉要求虚拟模式同时覆盖非全局与全局条目的 VMID 匹配/失配。",
    },
    "CK-PAGE": {
        "fg": "FG-PAGE",
        "fc": "FC-PAGE",
        "scenarios": ("S-PAGE-LEVEL",),
        "matrix_ids": (
            "M-PAGE-L1",
            "M-PAGE-L2",
            "M-PAGE-L3",
            "M-PAGE-BOUNDARY",
            "M-PAGE-N1",
        ),
        "group_definition": "PAGE_COVERAGE_DEF",
        "group_instance": "page_coverage",
        "sampler": "sample_page",
        "formal": True,
        "sampling_phase": "有效响应拍采样 hit、页类型与页内/边界外/末页/相邻页分类。",
        "note": "PPN 低位来源的正确性由独立大页模型比较验证，覆盖只统计类型与结果。",
    },
    "CK-CLEAR": {
        "fg": "FG-CLEAR",
        "fc": "FC-CLEAR",
        "scenarios": ("S-CLEAR-SFENCE",),
        "matrix_ids": (
            "M-CLEAR-POST-MISS",
            "M-CLEAR-SAME-CYCLE",
            "M-CLEAR-REWRITE",
            "M-CLEAR-NO-FENCE",
        ),
        "group_definition": "CLEAR_COVERAGE_DEF",
        "group_instance": "clear_coverage",
        "sampler": "sample_clear",
        "formal": True,
        "sampling_phase": "各有效响应拍采样 hit 与 fence 相位分类；同拍旧读的期望来自该沿去清除前的采样历史。",
        "note": "只对已确认的普通全局 sfence（rs1=rs2=1,hv=hg=0）计数。",
    },
    "CK-COLLISION": {
        "fg": "FG-COLLISION",
        "fc": "FC-COLLISION",
        "scenarios": ("S-COLLISION-SAME",),
        "matrix_ids": (
            "M-COLL-SAME-MASK",
            "M-COLL-NO-BYPASS",
            "M-COLL-NEXT-READ",
            "M-COLL-DIFF-WAY",
            "M-COLL-CROSS-ROUTE",
            "M-COLL-NEG-CTRL",
        ),
        "group_definition": "COLLISION_COVERAGE_DEF",
        "group_instance": "collision_coverage",
        "sampler": "sample_collision",
        "formal": True,
        "sampling_phase": "同拍读与下次读各自有效响应拍采样 hit、读写路关系与负对照分类。",
        "note": "控制分类要求至少覆盖一次只改写入路或同拍读目标的单字段负对照。",
    },
    "CK-WAY": {
        "fg": "FG-WAY",
        "fc": "FC-WAY",
        "scenarios": ("S-WAY-SINGLE", "S-WAY-DOUBLE"),
        "matrix_ids": (
            "M-WAY-FIRST",
            "M-WAY-LAST",
            "M-WAY-WAY-NEG",
            "M-WAY-DOUBLE-CONFLICT",
        ),
        "group_definition": "WAY_COVERAGE_DEF",
        "group_instance": "way_coverage",
        "sampler": "sample_way",
        "formal": True,
        "sampling_phase": "有效响应拍采样 hit、单命中 touch_ways、io_multiHit 与单/双命中分类；双命中 touch 精确拍位未确认，不进入正式目标。",
        "note": "双命中恢复（M-WAY-DOUBLE-RECOVER）、多命中路集合与 touch 精确拍位保持捕获在辅助诊断中，不造正式命中。",
    },
    "CK-RESP": {
        "fg": "FG-RESP",
        "fc": "FC-RESP",
        "scenarios": ("S-RESP-FIELDS",),
        "matrix_ids": (
            "M-RESP-S1-FIELDS",
            "M-RESP-S2-FIELDS",
            "M-RESP-PER-ROUTE",
            "M-RESP-FIELD-NEG",
        ),
        "group_definition": "RESPONSE_COVERAGE_DEF",
        "group_instance": "response_coverage",
        "sampler": "sample_response",
        "formal": True,
        "sampling_phase": "有效响应拍采样 hit、读路、s1/s2 条目范围、字段家族与正负对照分类。",
        "note": "字段值正确性由写入项与响应端口逐字段比较验证；PPN 高位语义保留为 OB-PPN-WIDTH 辅助诊断。",
    },
    "CK-COLD-TIMING": {
        "fg": "FG-COLD",
        "fc": "FC-COLD-TIMING",
        "scenarios": ("S-COLD-TIMING",),
        "matrix_ids": ("M-COLD-TIMING-VALID",),
        "group_definition": "COLD_TIMING_COVERAGE_DEF",
        "group_instance": "cold_timing_coverage",
        "sampler": "sample_cold_timing_diag",
        "formal": False,
        "sampling_phase": "复位后空泡拍与首个有效请求的诊断观察；capture=False 不进入正式目标。",
        "note": "inferred 缺口：流水寄存器未复位时序缺独立依据，不造命中。",
    },
    "CK-SECTOR-BITS": {
        "fg": "FG-SECTOR",
        "fc": "FC-SECTOR-BITS",
        "scenarios": ("S-SECTOR-BITS",),
        "matrix_ids": ("M-SECTOR-BITS-SEG",),
        "group_definition": "SECTOR_BITS_COVERAGE_DEF",
        "group_instance": "sector_bits_coverage",
        "sampler": "sample_sector_bits_diag",
        "formal": False,
        "sampling_phase": "位域与单比特变化的诊断观察；capture=False 不进入正式目标。",
        "note": "inferred 缺口：tag/vpn/valididx 位段缺设计文档确认，不造命中。",
    },
    "CK-ID-DETAIL": {
        "fg": "FG-ID",
        "fc": "FC-ID-DETAIL",
        "scenarios": ("S-ID-MODE",),
        "matrix_ids": ("M-ID-MODE-ENCODE", "M-ID-PTEIDX"),
        "group_definition": "IDENTITY_DETAIL_COVERAGE_DEF",
        "group_instance": "identity_detail_coverage",
        "sampler": "sample_identity_detail_diag",
        "formal": False,
        "sampling_phase": "s2xlate 编码与 pteidx 匹配的诊断观察；capture=False 不进入正式目标。",
        "note": "inferred/OB-PTEIDX 缺口：模式编码与 pteidx 规则缺独立依据，不造命中。",
    },
    "CK-PAGE-DETAIL": {
        "fg": "FG-PAGE",
        "fc": "FC-PAGE-DETAIL",
        "scenarios": ("S-PAGE-BITS",),
        "matrix_ids": ("M-PAGE-BITS-SEG",),
        "group_definition": "PAGE_DETAIL_COVERAGE_DEF",
        "group_instance": "page_detail_coverage",
        "sampler": "sample_page_detail_diag",
        "formal": False,
        "sampling_phase": "level 位段与 N=1 低位替换的诊断观察；capture=False 不进入正式目标。",
        "note": "inferred 缺口：位段映射缺设计文档确认，不造命中。",
    },
    "CK-CLEAR-DETAIL": {
        "fg": "FG-CLEAR",
        "fc": "FC-CLEAR-DETAIL",
        "scenarios": ("S-CLEAR-FIELDS",),
        "matrix_ids": ("M-CLEAR-FIELDS-MATCH",),
        "group_definition": "CLEAR_DETAIL_COVERAGE_DEF",
        "group_instance": "clear_detail_coverage",
        "sampler": "sample_clear_detail_diag",
        "formal": False,
        "sampling_phase": "非普通全局 sfence 字段变化的诊断观察；capture=False 不进入正式目标。",
        "note": "inferred 缺口：sfence 字段匹配范围与同拍顺序缺独立条款，不造命中。",
    },
    "CK-COLLISION-DETAIL": {
        "fg": "FG-COLLISION",
        "fc": "FC-COLLISION-DETAIL",
        "scenarios": ("S-COLLISION-MASK",),
        "matrix_ids": ("M-COLL-MASK-RANGE",),
        "group_definition": "COLLISION_DETAIL_COVERAGE_DEF",
        "group_instance": "collision_detail_coverage",
        "sampler": "sample_collision_detail_diag",
        "formal": False,
        "sampling_phase": "way 0/47/中段与越界 wayIdx 屏蔽范围的诊断观察；capture=False 不进入正式目标。",
        "note": "inferred 缺口：屏蔽范围与越界写行为缺独立依据，不造命中。",
    },
    "CK-WAY-DETAIL": {
        "fg": "FG-WAY",
        "fc": "FC-WAY-DETAIL",
        "scenarios": ("S-WAY-TIMING", "S-WAY-RECOVER", "S-WAY-MULTIHIT-SET"),
        "matrix_ids": (
            "M-WAY-TIMING",
            "M-WAY-DOUBLE-RECOVER",
            "M-WAY-MULTIHIT-SET",
        ),
        "group_definition": "WAY_DETAIL_COVERAGE_DEF",
        "group_instance": "way_detail_coverage",
        "sampler": "sample_way_detail_diag",
        "formal": False,
        "sampling_phase": "touch 精确拍位、多命中路集合与双命中恢复的诊断观察；capture=False 不进入正式目标。",
        "note": "inferred/OB-TOUCH-TIMING/OB-MULTIHIT-SET/OB-MULTIHIT-RECOVER 缺口，不造命中。",
    },
    "CK-RESP-DETAIL": {
        "fg": "FG-RESP",
        "fc": "FC-RESP-DETAIL",
        "scenarios": ("S-RESP-MAPPING",),
        "matrix_ids": ("M-RESP-MAP-FIELDS",),
        "group_definition": "RESPONSE_DETAIL_COVERAGE_DEF",
        "group_instance": "response_detail_coverage",
        "sampler": "sample_response_detail_diag",
        "formal": False,
        "sampling_phase": "s1/s2 权限与 pbmt 逐位映射的诊断观察；capture=False 不进入正式目标。",
        "note": "inferred 缺口：字段映射缺设计文档确认，不造命中。",
    },
    "CK-RESP-PPN-WIDTH": {
        "fg": "FG-RESP",
        "fc": "FC-RESP",
        "scenarios": ("S-RESP-PPN-WIDTH",),
        "matrix_ids": ("M-RESP-PPN-HIGH",),
        "group_definition": "RESPONSE_PPN_WIDTH_COVERAGE_DEF",
        "group_instance": "response_ppn_width_coverage",
        "sampler": "sample_response_ppn_width_diag",
        "formal": False,
        "sampling_phase": "PPN 高位非零写入的诊断观察；capture=False 不进入正式目标。",
        "note": "OB-PPN-WIDTH 缺口：写口截断与 TLB_3 消费者合同缺失，不造命中。",
    },
    "CK-HWPREFETCH": {
        "fg": "FG-HWPREFETCH",
        "fc": "FC-HWPREFETCH",
        "scenarios": ("S-HWPREFETCH",),
        "matrix_ids": ("M-HWPREFETCH-PORTS",),
        "group_definition": "HWPREFETCH_COVERAGE_DEF",
        "group_instance": "hwprefetch_coverage",
        "sampler": "sample_hwprefetch_diag",
        "formal": False,
        "sampling_phase": "预取/清除/特权冲刷相关端口的诊断观察；capture=False 不进入正式目标。",
        "note": "open 缺口：无独立行为条款与合法取值域，不造命中。",
    },
}

__all__ = [
    "FORMAL_COVERAGE_GROUPS",
    "DIAGNOSTIC_COVERAGE_GROUPS",
    "SAMPLE_ENTRIES",
    "DIAGNOSTIC_SAMPLE_ENTRIES",
    "COVERAGE_TRACEABILITY",
    "cold_coverage",
    "sector_coverage",
    "identity_coverage",
    "page_coverage",
    "clear_coverage",
    "collision_coverage",
    "way_coverage",
    "response_coverage",
    "cold_timing_coverage",
    "sector_bits_coverage",
    "identity_detail_coverage",
    "page_detail_coverage",
    "clear_detail_coverage",
    "collision_detail_coverage",
    "way_detail_coverage",
    "response_detail_coverage",
    "response_ppn_width_coverage",
    "hwprefetch_coverage",
    "sample_cold",
    "sample_sector",
    "sample_identity",
    "sample_page",
    "sample_clear",
    "sample_collision",
    "sample_way",
    "sample_response",
]
