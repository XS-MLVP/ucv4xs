"""Functional coverage model for TlbStorageWrapper_1.

Design/verification sources:
- ut_project/docs/spec/design/TlbStorageWrapper_1.md (12 FG / 12 FC / 12 CK)
- ut_project/docs/spec/verification/TlbStorageWrapper_1.md (scenarios / matrix)

Formal groups (capture=True) cover the 7 confirmed checkpoints that have
planned matrix units: CK-COLD, CK-SECTOR, CK-ID, CK-PAGE, CK-CLEAR,
CK-COLLISION, CK-REPLACE.  Diagnostic groups (capture=False) record the 5
inferred/open checkpoints without claiming confirmed coverage or
contributing hits toward the formal goal; capture=False is the exclusion
mechanism (Toffee requires a positive-weight item per group).

Every cover point / cross description starts with the associated checkpoint
ID in the literal form ``[CK-...]`` and states its counting source:
- 实际激励 / 实际激励上下文: stimulus or legal scenario context observed
- DUT 实测: actual response snapshot from the DUT
"""

from toffee import Bin, CoverGroupDef, CoverPointDef, Iff

__all__ = [
    "FORMAL_GROUPS",
    "DIAGNOSTIC_GROUPS",
    "ALL_GROUPS",
    "SAMPLE_ENTRIES",
    "TRACEABILITY",
    "sample_cold",
    "sample_sector",
    "sample_id",
    "sample_page",
    "sample_clear",
    "sample_collision",
    "sample_replace",
    "sample_s2xlate",
    "sample_perm",
    "sample_multihit",
    "sample_prefetch",
    "sample_fencevar",
    "validate_traceability",
]


# ---------------------------------------------------------------------------
# Formal functional coverage: confirmed checkpoints with planned matrix units
# ---------------------------------------------------------------------------

COLD_GROUP = CoverGroupDef(
    "FG-COLD",
    (
        CoverPointDef(
            "request_mask",
            {
                "bubble": Bin.values(0),
                "single_port_0": Bin.values(1),
                "single_port_1": Bin.values(2),
                "single_port_2": Bin.values(4),
                "single_port_3": Bin.values(8),
                "all_four_ports": Bin.values(15),
            },
            description=(
                "[CK-COLD] 上拍 io_r_req_N_valid 有效掩码：逐读口 0..3、4 口并发与全空泡拍；"
                "计数来源：实际激励（上升沿采样的请求有效掩码）"
            ),
        ),
        CoverPointDef(
            "hit",
            {"miss": Bin.values(0)},
            iff=Iff.not_equals("request_mask", 0),
            description=(
                "[CK-COLD] 有效读口在响应拍 io_r_resp_N_bits_hit 的实测命中指示（空表期望 miss）；"
                "计数来源：DUT 实测；空泡拍门控不计数"
            ),
        ),
    ),
    description=(
        "FG-COLD / FC-COLD: 复位释放后空表查询与空泡期不消费；"
        "观察上拍请求有效掩码与响应拍 hit。"
    ),
).instantiate("TlbStorageWrapper_1.FG-COLD")


SECTOR_GROUP = CoverGroupDef(
    "FG-SECTOR",
    (
        CoverPointDef(
            "port",
            {
                "port_0": Bin.values(0),
                "port_1": Bin.values(1),
                "port_2": Bin.values(2),
                "port_3": Bin.values(3),
            },
            description=(
                "[CK-SECTOR] 实际响应读口编号 0..3（轮转覆盖 4 个独立读口）；"
                "计数来源：实际激励/事务身份"
            ),
        ),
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
            description=(
                "[CK-SECTOR] 读请求 VPN[2:0] 子页索引 0..7（valididx/ppn_low 选择）；"
                "计数来源：实际激励字段"
            ),
        ),
        CoverPointDef(
            "concurrency",
            {
                "single": Bin.values("single"),
                "same_page_4port": Bin.values("same_page_4port"),
                "diff_page_4port": Bin.values("diff_page_4port"),
            },
            description=(
                "[CK-SECTOR] 4 读口并发形态：单口、同页 4 口并发、异页混合 4 口并发；"
                "计数来源：实际激励批"
            ),
        ),
        CoverPointDef(
            "sector_case",
            {
                "valid_subpage": Bin.values("valid_subpage"),
                "unset_subpage": Bin.values("unset_subpage"),
                "valididx_cleared": Bin.values("valididx_cleared"),
                "unwritten_page": Bin.values("unwritten_page"),
            },
            description=(
                "[CK-SECTOR] 正例有效子页、未置位子页负对照、valididx 清零负对照与"
                "未写入页负对照；计数来源：实际激励上下文"
            ),
        ),
        CoverPointDef(
            "hit",
            {"miss": Bin.values(0), "hit": Bin.values(1)},
            description=(
                "[CK-SECTOR] 响应拍 io_r_resp_N_bits_hit 实测值；"
                "计数来源：DUT 实测（命中时另比较 ppn_0）"
            ),
        ),
    ),
    description=(
        "FG-SECTOR / FC-SECTOR: 8 子页有效位选择与 4 个独立读口并发查询；"
        "观察请求端口、VPN[2:0]、并发形态与响应 hit/ppn_0。"
    ),
).instantiate("TlbStorageWrapper_1.FG-SECTOR")


ID_GROUP = CoverGroupDef(
    "FG-ID",
    (
        CoverPointDef(
            "id_case",
            {
                "non_global_asid_hit": Bin.values("non_global_asid_hit"),
                "non_global_asid_miss": Bin.values("non_global_asid_miss"),
                "non_global_asid_restore": Bin.values("non_global_asid_restore"),
                "non_global_vmid_hit": Bin.values("non_global_vmid_hit"),
                "non_global_vmid_miss": Bin.values("non_global_vmid_miss"),
                "non_global_vmid_restore": Bin.values("non_global_vmid_restore"),
                "global_asid_exempt_hit": Bin.values("global_asid_exempt_hit"),
                "global_vmid_hit": Bin.values("global_vmid_hit"),
                "global_vmid_miss": Bin.values("global_vmid_miss"),
                "global_vmid_restore": Bin.values("global_vmid_restore"),
            },
            description=(
                "[CK-ID] 标识匹配场景类别：非全局/全局 × ASID/VMID 的命中、"
                "单改失配与恢复；计数来源：实际激励与上下文（条目 perm_g、被改标识字段与阶段）"
            ),
        ),
        CoverPointDef(
            "hit",
            {"miss": Bin.values(0), "hit": Bin.values(1)},
            description=(
                "[CK-ID] 响应拍 io_r_resp_N_bits_hit 实测值；"
                "计数来源：DUT 实测"
            ),
        ),
    ),
    description=(
        "FG-ID / FC-ID: ASID/VMID 标识匹配、失配与全局项豁免；"
        "观察标识上下文、响应 hit 与标识相关输出字段。"
    ),
).instantiate("TlbStorageWrapper_1.FG-ID")


PAGE_GROUP = CoverGroupDef(
    "FG-PAGE",
    (
        CoverPointDef(
            "page_kind",
            {
                "l1_in": Bin.values("l1_in"),
                "l1_last": Bin.values("l1_last"),
                "l1_adj": Bin.values("l1_adj"),
                "l2_in": Bin.values("l2_in"),
                "l2_last": Bin.values("l2_last"),
                "l2_adj": Bin.values("l2_adj"),
                "l3_in": Bin.values("l3_in"),
                "l3_last": Bin.values("l3_last"),
                "l3_adj": Bin.values("l3_adj"),
                "n1_in": Bin.values("n1_in"),
                "n1_adj": Bin.values("n1_adj"),
            },
            description=(
                "[CK-PAGE] 大页 level 1/2/3 与 N=1 零级的边界内、末页与相邻边界外查询类别；"
                "计数来源：实际激励与独立页模型分类"
            ),
        ),
        CoverPointDef(
            "hit",
            {"miss": Bin.values(0), "hit": Bin.values(1)},
            description=(
                "[CK-PAGE] 响应拍 io_r_resp_N_bits_hit 实测值；"
                "计数来源：DUT 实测（命中时另比较 ppn_0 低位）"
            ),
        ),
    ),
    description=(
        "FG-PAGE / FC-PAGE: 大页 level/N 与 VPN 边界内外命中及 PPN 低位拼接；"
        "观察请求 VPN 边界、响应 hit 与 ppn_0 低位。"
    ),
).instantiate("TlbStorageWrapper_1.FG-PAGE")


CLEAR_GROUP = CoverGroupDef(
    "FG-CLEAR",
    (
        CoverPointDef(
            "clear_case",
            {
                "old_read_hit": Bin.values("old_read_hit"),
                "post_fence_new_miss": Bin.values("post_fence_new_miss"),
                "reset_clear_miss": Bin.values("reset_clear_miss"),
                "reset_rewrite_hit": Bin.values("reset_rewrite_hit"),
            },
            description=(
                "[CK-CLEAR] 普通全局 sfence 前旧读命中、沿后新读失配、"
                "复位清空失配与重写恢复命中；计数来源：实际激励上下文"
            ),
        ),
        CoverPointDef(
            "hit",
            {"miss": Bin.values(0), "hit": Bin.values(1)},
            description=(
                "[CK-CLEAR] 响应拍 io_r_resp_N_bits_hit 实测值；"
                "计数来源：DUT 实测"
            ),
        ),
    ),
    description=(
        "FG-CLEAR / FC-CLEAR: 普通全局 sfence 清除已命中条目且重写可恢复命中；"
        "观察栅栏前后与复位重写查询的 hit。"
    ),
).instantiate("TlbStorageWrapper_1.FG-CLEAR")


COLLISION_GROUP = CoverGroupDef(
    "FG-COLLISION",
    (
        CoverPointDef(
            "collision_case",
            {
                "sameway_old_excluded": Bin.values("sameway_old_excluded"),
                "nobypass_new_miss": Bin.values("nobypass_new_miss"),
                "next_new_visible": Bin.values("next_new_visible"),
                "diffway_old_hit": Bin.values("diffway_old_hit"),
                "crossport_other_hit": Bin.values("crossport_other_hit"),
            },
            description=(
                "[CK-COLLISION] 同拍读写同路旧目标排除、碰撞拍读新键无旁路、"
                "后续新读可见、异路旧键命中与跨读口无串扰；计数来源：实际激励上下文"
            ),
        ),
        CoverPointDef(
            "hit",
            {"miss": Bin.values(0), "hit": Bin.values(1)},
            description=(
                "[CK-COLLISION] 响应拍 io_r_resp_N_bits_hit 实测值；"
                "计数来源：DUT 实测（命中时另比较 ppn_0）"
            ),
        ),
    ),
    description=(
        "FG-COLLISION / FC-COLLISION: 同拍读写碰撞时旧值排除、无同沿旁路、"
        "下次读可见新值；观察碰撞拍与后续读 hit/ppn_0。"
    ),
).instantiate("TlbStorageWrapper_1.FG-COLLISION")


REPLACE_GROUP = CoverGroupDef(
    "FG-REPLACE",
    (
        CoverPointDef(
            "replace_case",
            {
                "interval_a_hit": Bin.values("interval_a_hit"),
                "interval_b_hit": Bin.values("interval_b_hit"),
                "consec_last_hit": Bin.values("consec_last_hit"),
                "full_fill_48": Bin.values("full_fill_48"),
                "full_last_hit": Bin.values("full_last_hit"),
            },
            description=(
                "[CK-REPLACE] 间隔写 A/B 重查、连续写最后键重查、"
                "48 路满表填充与满表替换后最后键重查；计数来源：实际激励上下文"
            ),
        ),
        CoverPointDef(
            "write_spacing",
            {
                "spaced": Bin.values("spaced"),
                "consecutive": Bin.values("consecutive"),
            },
            description=(
                "[CK-REPLACE] 写入间隔形态：写后留空闲拍与连续两拍写；"
                "计数来源：实际激励时序"
            ),
        ),
        CoverPointDef(
            "hit",
            {"hit": Bin.values(1)},
            description=(
                "[CK-REPLACE] 写后重查最后写入键的响应拍 io_r_resp_N_bits_hit 实测值"
                "（合规 DUT 应命中）；计数来源：DUT 实测"
            ),
        ),
    ),
    description=(
        "FG-REPLACE / FC-REPLACE: 替换路由下间隔写与连续写的写可见性；"
        "观察每次写后重查最后写入键的 hit/ppn_0，共存仅记录。"
    ),
).instantiate("TlbStorageWrapper_1.FG-REPLACE")


# ---------------------------------------------------------------------------
# Diagnostic coverage: inferred/open checkpoints (capture=False, excluded)
# ---------------------------------------------------------------------------

S2XLATE_GROUP = CoverGroupDef(
    "FG-S2XLATE",
    (
        CoverPointDef(
            "two_stage_port",
            {
                "port_0": Bin.values(0),
                "port_1": Bin.values(1),
                "port_2": Bin.values(2),
            },
            description=(
                "[CK-S2XLATE] 非零 s2xlate 命中时读口 0..2 两阶段字段观察端口"
                "（读口 3 缺端口 OBS-P3-S2/R-07）；计数来源：DUT 实测；"
                "R-01 未确认，仅诊断记录不计入目标"
            ),
        ),
        CoverPointDef(
            "s2xlate_mode",
            {
                "mode_1": Bin.values(1),
                "mode_2": Bin.values(2),
                "mode_3": Bin.values(3),
            },
            description=(
                "[CK-S2XLATE] 非零 s2xlate 编码 1/2/3 的回归记录；"
                "计数来源：实际激励；R-01 未确认，仅诊断记录"
            ),
        ),
        CoverPointDef(
            "s2xlate2_asid_probe",
            {"probe": Bin.values("probe")},
            description=(
                "[CK-S2XLATE] S-ID-S2X2/M-ID-S2X2-ASID 的 s2xlate==2 ASID 豁免探针"
                "（R-01 待确认）；计数来源：实际激励；仅诊断记录"
            ),
        ),
    ),
    description=(
        "FG-S2XLATE / FC-S2XLATE: 非零 s2xlate 两阶段字段回归记录"
        "（inferred，R-01/R-07 未确认，不计入硬件通过）。"
    ),
).instantiate("TlbStorageWrapper_1.FG-S2XLATE", capture=False)


PERM_GROUP = CoverGroupDef(
    "FG-PERM",
    (
        CoverPointDef(
            "field_family",
            {
                "perm_0": Bin.values("perm_0"),
                "perm_1": Bin.values("perm_1"),
                "g_perm_0": Bin.values("g_perm_0"),
                "g_perm_1": Bin.values("g_perm_1"),
                "pbmt_0": Bin.values("pbmt_0"),
                "pbmt_1": Bin.values("pbmt_1"),
                "g_pbmt_0": Bin.values("g_pbmt_0"),
                "g_pbmt_1": Bin.values("g_pbmt_1"),
                "pf_af": Bin.values("pf_af"),
            },
            description=(
                "[CK-PERM] 权限/pbmt/pf/af 字段族回归记录；"
                "计数来源：DUT 实测响应字段；R-02 未确认，仅诊断记录"
            ),
        ),
        CoverPointDef(
            "perm_port",
            {
                "port_0": Bin.values(0),
                "port_1": Bin.values(1),
                "port_2": Bin.values(2),
                "port_3": Bin.values(3),
            },
            description=(
                "[CK-PERM] 权限字段观察读口 0..3（读口 3 只导单阶段）；"
                "计数来源：实际激励/事务身份；R-02 未确认，仅诊断记录"
            ),
        ),
    ),
    description=(
        "FG-PERM / FC-PERM: 条目权限位、pbmt 与 pf/af 标志传播的回归记录"
        "（inferred，R-02 未确认，不计入硬件通过）。"
    ),
).instantiate("TlbStorageWrapper_1.FG-PERM", capture=False)


MULTIHIT_GROUP = CoverGroupDef(
    "FG-MULTIHIT",
    (
        CoverPointDef(
            "multihit_case",
            {
                "multi_hit_indicator": Bin.values("multi_hit_indicator"),
                "hit_suppressed": Bin.values("hit_suppressed"),
            },
            description=(
                "[CK-MULTIHIT] io_multiHit 有效与对应读口 hit 抑制的回归记录"
                "（io_multiHit 为 4 口 OR，按口归因受 OBS-MULTIHIT 限制）；"
                "计数来源：DUT 实测；R-03 未确认，仅诊断记录"
            ),
        ),
    ),
    description=(
        "FG-MULTIHIT / FC-MULTIHIT: 多路同时命中时 io_multiHit 与 hit 抑制的回归记录"
        "（inferred，R-03 未确认，不计入硬件通过）。"
    ),
).instantiate("TlbStorageWrapper_1.FG-MULTIHIT", capture=False)


PREFETCH_GROUP = CoverGroupDef(
    "FG-PREFETCH",
    (
        CoverPointDef(
            "prefetch_case",
            {
                "pf_clear_applied": Bin.values("pf_clear_applied"),
                "pf_refresh_enabled": Bin.values("pf_refresh_enabled"),
                "non_prefetch_retained": Bin.values("non_prefetch_retained"),
            },
            description=(
                "[CK-PREFETCH] io_pfClear 清除、io_csr_pfRefresh_enable 刷新与"
                "非预取条目保留范围的回归记录；计数来源：DUT 实测；"
                "R-04 未确认，仅诊断记录"
            ),
        ),
    ),
    description=(
        "FG-PREFETCH / FC-PREFETCH: fromHwPrefetch、pfRefresh_enable 与 pfClear "
        "影响的回归记录（inferred，R-04 未确认，不计入硬件通过）。"
    ),
).instantiate("TlbStorageWrapper_1.FG-PREFETCH", capture=False)


FENCEVAR_GROUP = CoverGroupDef(
    "FG-FENCEVAR",
    (
        CoverPointDef(
            "fence_variant",
            {
                "by_addr": Bin.values("by_addr"),
                "by_id": Bin.values("by_id"),
                "hv_hg": Bin.values("hv_hg"),
                "fence_virt": Bin.values("fence_virt"),
                "mbmc": Bin.values("mbmc"),
                "same_cycle_timing": Bin.values("same_cycle_timing"),
            },
            description=(
                "[CK-FENCEVAR] 扩展 sfence 变体（addr/id/hv/hg/fenceVirt/mbmc）"
                "与同拍时序的回归记录；计数来源：实际激励；"
                "R-05 open，规则未定，仅诊断记录"
            ),
        ),
    ),
    description=(
        "FG-FENCEVAR / FC-FENCEVAR: 扩展 sfence 变体失效范围的回归记录"
        "（open，R-05 未确认，不计入硬件通过）。"
    ),
).instantiate("TlbStorageWrapper_1.FG-FENCEVAR", capture=False)


FORMAL_GROUPS = (
    COLD_GROUP,
    SECTOR_GROUP,
    ID_GROUP,
    PAGE_GROUP,
    CLEAR_GROUP,
    COLLISION_GROUP,
    REPLACE_GROUP,
)

DIAGNOSTIC_GROUPS = (
    S2XLATE_GROUP,
    PERM_GROUP,
    MULTIHIT_GROUP,
    PREFETCH_GROUP,
    FENCEVAR_GROUP,
)

ALL_GROUPS = FORMAL_GROUPS + DIAGNOSTIC_GROUPS


# ---------------------------------------------------------------------------
# Sampling entry points
#
# Transaction snapshots are captured by the environment monitor on the
# response beat (the beat after the rising edge that sampled the request).
# Each formal group uses exactly one sampling method: manual sample() from
# this single consumption path (comparison and sampling share the snapshot).
# ---------------------------------------------------------------------------


def sample_cold(request_mask, hit):
    """Sample FG-COLD (CK-COLD) on every response beat.

    Args:
        request_mask: bitmask of io_r_req_N_valid sampled on the previous
            rising edge (0 bubble, 1/2/4/8 single port 0..3, 15 all four).
        hit: actual io_r_resp_N_bits_hit for the consumed port (or all four
            equal); ignored by the hit point when request_mask == 0.
    """
    COLD_GROUP.sample({"request_mask": int(request_mask), "hit": int(hit)})


def sample_sector(port, subpage, concurrency, sector_case, hit):
    """Sample FG-SECTOR (CK-SECTOR) on the response beat of a read request.

    Args:
        port: read port index 0..3 that owned the sampled request.
        subpage: request VPN[2:0] subpage index 0..7.
        concurrency: 'single', 'same_page_4port' or 'diff_page_4port'.
        sector_case: 'valid_subpage', 'unset_subpage', 'valididx_cleared' or
            'unwritten_page'.
        hit: actual io_r_resp_N_bits_hit of that port.
    """
    SECTOR_GROUP.sample(
        {
            "port": int(port),
            "subpage": int(subpage),
            "concurrency": concurrency,
            "sector_case": sector_case,
            "hit": int(hit),
        }
    )


def sample_id(id_case, hit):
    """Sample FG-ID (CK-ID) on the response beat of an identification query.

    Args:
        id_case: one of the ten non_global/global x asid/vmid hit/miss/restore
            categories defined in the cover point.
        hit: actual io_r_resp_N_bits_hit of the queried port.
    """
    ID_GROUP.sample({"id_case": id_case, "hit": int(hit)})


def sample_page(page_kind, hit):
    """Sample FG-PAGE (CK-PAGE) on the response beat of a page query.

    Args:
        page_kind: l1_in/l1_last/l1_adj, l2_in/l2_last/l2_adj,
            l3_in/l3_last/l3_adj, n1_in or n1_adj.
        hit: actual io_r_resp_N_bits_hit of the queried port.
    """
    PAGE_GROUP.sample({"page_kind": page_kind, "hit": int(hit)})


def sample_clear(clear_case, hit):
    """Sample FG-CLEAR (CK-CLEAR) on fence/reset recovery response beats.

    Args:
        clear_case: 'old_read_hit', 'post_fence_new_miss',
            'reset_clear_miss' or 'reset_rewrite_hit'.
        hit: actual io_r_resp_N_bits_hit of the queried port.
    """
    CLEAR_GROUP.sample({"clear_case": clear_case, "hit": int(hit)})


def sample_collision(collision_case, hit):
    """Sample FG-COLLISION (CK-COLLISION) on collision/follow-up beats.

    Args:
        collision_case: 'sameway_old_excluded', 'nobypass_new_miss',
            'next_new_visible', 'diffway_old_hit' or 'crossport_other_hit'.
        hit: actual io_r_resp_N_bits_hit of the sampled port.
    """
    COLLISION_GROUP.sample({"collision_case": collision_case, "hit": int(hit)})


def sample_replace(replace_case, write_spacing, hit):
    """Sample FG-REPLACE (CK-REPLACE) on the recheck beat after each write.

    Args:
        replace_case: 'interval_a_hit', 'interval_b_hit', 'consec_last_hit',
            'full_fill_48' or 'full_last_hit'.
        write_spacing: 'spaced' (idle beat after write) or 'consecutive'.
        hit: actual io_r_resp_N_bits_hit of the recheck query.
    """
    REPLACE_GROUP.sample(
        {
            "replace_case": replace_case,
            "write_spacing": write_spacing,
            "hit": int(hit),
        }
    )


def sample_s2xlate(two_stage_port=-1, s2xlate_mode=-1, s2xlate2_asid_probe="none"):
    """Sample diagnostic FG-S2XLATE (CK-S2XLATE); capture=False."""
    S2XLATE_GROUP.sample(
        {
            "two_stage_port": int(two_stage_port),
            "s2xlate_mode": int(s2xlate_mode),
            "s2xlate2_asid_probe": s2xlate2_asid_probe,
        }
    )


def sample_perm(field_family="none", perm_port=-1):
    """Sample diagnostic FG-PERM (CK-PERM); capture=False."""
    PERM_GROUP.sample(
        {"field_family": field_family, "perm_port": int(perm_port)}
    )


def sample_multihit(multihit_case="none"):
    """Sample diagnostic FG-MULTIHIT (CK-MULTIHIT); capture=False."""
    MULTIHIT_GROUP.sample({"multihit_case": multihit_case})


def sample_prefetch(prefetch_case="none"):
    """Sample diagnostic FG-PREFETCH (CK-PREFETCH); capture=False."""
    PREFETCH_GROUP.sample({"prefetch_case": prefetch_case})


def sample_fencevar(fence_variant="none"):
    """Sample diagnostic FG-FENCEVAR (CK-FENCEVAR); capture=False."""
    FENCEVAR_GROUP.sample({"fence_variant": fence_variant})


# ---------------------------------------------------------------------------
# Checkpoint / scenario / matrix / coverage traceability
# ---------------------------------------------------------------------------

SAMPLE_ENTRIES = {
    "CK-COLD": sample_cold,
    "CK-SECTOR": sample_sector,
    "CK-ID": sample_id,
    "CK-PAGE": sample_page,
    "CK-CLEAR": sample_clear,
    "CK-COLLISION": sample_collision,
    "CK-REPLACE": sample_replace,
    "CK-S2XLATE": sample_s2xlate,
    "CK-PERM": sample_perm,
    "CK-MULTIHIT": sample_multihit,
    "CK-PREFETCH": sample_prefetch,
    "CK-FENCEVAR": sample_fencevar,
}

TRACEABILITY = {
    "CK-COLD": {
        "requirement": "FC-COLD",
        "group": "FG-COLD",
        "formal": True,
        "scenarios": [
            "S-COLD-PERPORT",
            "S-COLD-4PORT",
            "S-COLD-BUBBLE",
            "S-COV-EMPTY-DOMAIN",
            "S-COV-RESET-EMPTY",
        ],
        "matrix_units": [
            "M-COLD-PERPORT",
            "M-COLD-4PORT",
            "M-COLD-BUBBLE",
            "M-COV-EMPTY-DOMAIN",
            "M-COV-RESET-EMPTY",
        ],
        "sampling_entry": "sample_cold",
        "status": "confirmed/planned",
    },
    "CK-SECTOR": {
        "requirement": "FC-SECTOR",
        "group": "FG-SECTOR",
        "formal": True,
        "scenarios": [
            "S-SECTOR-POS",
            "S-SECTOR-NEG-SUBPAGE",
            "S-SECTOR-NEG-VALIDIDX",
            "S-SECTOR-8SUB",
            "S-SECTOR-SAMEPAGE",
            "S-SECTOR-DIFFPAGE",
            "S-COV-LEAF-PPN",
        ],
        "matrix_units": [
            "M-SECTOR-HIT-PPN",
            "M-SECTOR-PORT-ROTATE",
            "M-SECTOR-MISS-SUBPAGE",
            "M-SECTOR-MISS-VALIDIDX",
            "M-SECTOR-8SUB",
            "M-SECTOR-SAMEPAGE",
            "M-SECTOR-DIFFPAGE",
            "M-COV-LEAF-CONDITIONAL",
        ],
        "sampling_entry": "sample_sector",
        "status": "confirmed/planned",
    },
    "CK-ID": {
        "requirement": "FC-ID",
        "group": "FG-ID",
        "formal": True,
        "scenarios": ["S-ID-ASID", "S-ID-VMID", "S-ID-GLOBAL"],
        "matrix_units": [
            "M-ID-ASID-MISS",
            "M-ID-ASID-RESTORE",
            "M-ID-VMID-MISS",
            "M-ID-VMID-RESTORE",
            "M-ID-GLOBAL-ASID-EXEMPT",
            "M-ID-GLOBAL-VMID-CHECK",
        ],
        "sampling_entry": "sample_id",
        "status": "confirmed/planned",
        "residual": {
            "S-ID-S2X2": "M-ID-S2X2-ASID gap (R-01); diagnostic probe in FG-S2XLATE",
        },
    },
    "CK-PAGE": {
        "requirement": "FC-PAGE",
        "group": "FG-PAGE",
        "formal": True,
        "scenarios": [
            "S-PAGE-L1",
            "S-PAGE-L2",
            "S-PAGE-L3",
            "S-PAGE-N1",
        ],
        "matrix_units": [
            "M-PAGE-L1-HIT",
            "M-PAGE-L1-LAST",
            "M-PAGE-L1-ADJ",
            "M-PAGE-L2-HIT",
            "M-PAGE-L2-LAST",
            "M-PAGE-L2-ADJ",
            "M-PAGE-L3-HIT",
            "M-PAGE-L3-LAST",
            "M-PAGE-L3-ADJ",
            "M-PAGE-N1-HIT",
            "M-PAGE-N1-ADJ",
        ],
        "sampling_entry": "sample_page",
        "status": "confirmed/planned",
        "residual": {"R-08": "PPN high bits unproven; low-bit replacement only"},
    },
    "CK-CLEAR": {
        "requirement": "FC-CLEAR",
        "group": "FG-CLEAR",
        "formal": True,
        "scenarios": ["S-CLEAR-SEPARATE", "S-CLEAR-RESET-RECOVER"],
        "matrix_units": [
            "M-CLEAR-OLD-HIT",
            "M-CLEAR-NEW-MISS",
            "M-CLEAR-RESET-CLEAR",
            "M-CLEAR-RESET-REWRITE",
        ],
        "sampling_entry": "sample_clear",
        "status": "confirmed/planned",
        "residual": {
            "S-CLEAR-SAMECYCLE": "M-CLEAR-SAMECYCLE gap; same-cycle boundary pending design confirmation",
        },
    },
    "CK-COLLISION": {
        "requirement": "FC-COLLISION",
        "group": "FG-COLLISION",
        "formal": True,
        "scenarios": [
            "S-COLLISION-NOBYPASS",
            "S-COLLISION-SAME",
            "S-COLLISION-CROSS",
        ],
        "matrix_units": [
            "M-COLLISION-NOBYPASS",
            "M-COLLISION-NEXT-NEW",
            "M-COLLISION-OLDMASK",
            "M-COLLISION-SAME-NEXT-NEW",
            "M-COLLISION-DIFFWAY",
            "M-COLLISION-CROSSPORT",
        ],
        "sampling_entry": "sample_collision",
        "status": "confirmed/planned",
        "residual": {"R-06": "exact victim way not judged, only last-write visibility"},
    },
    "CK-REPLACE": {
        "requirement": "FC-REPLACE",
        "group": "FG-REPLACE",
        "formal": True,
        "scenarios": [
            "S-REPLACE-INTERVAL",
            "S-REPLACE-CONSEC",
            "S-REPLACE-FULL",
            "S-COV-FILL-ALL-WAYS",
        ],
        "matrix_units": [
            "M-REPLACE-INTERVAL-A",
            "M-REPLACE-INTERVAL-B",
            "M-REPLACE-CONSEC-LAST",
            "M-REPLACE-FULL-LAST",
            "M-COV-LAST-WRITE",
        ],
        "sampling_entry": "sample_replace",
        "status": "confirmed/planned",
        "residual": {
            "M-REPLACE-COEXIST": "na: coexistence recorded only, not a pass/fail criterion (R-06)",
        },
    },
    "CK-S2XLATE": {
        "requirement": "FC-S2XLATE",
        "group": "FG-S2XLATE",
        "formal": False,
        "scenarios": ["S-S2XLATE-FIELDS", "S-S2XLATE-P3"],
        "matrix_units": ["M-S2XLATE-FIELDS", "M-S2XLATE-P3"],
        "sampling_entry": "sample_s2xlate",
        "status": "inferred/gap",
        "residual": {"R-01": "no independent parent contract", "R-07": "read port 3 two-stage fields not exported"},
    },
    "CK-PERM": {
        "requirement": "FC-PERM",
        "group": "FG-PERM",
        "formal": False,
        "scenarios": ["S-PERM-FIELDS"],
        "matrix_units": ["M-PERM-PERM", "M-PERM-PBMT", "M-PERM-PFAF"],
        "sampling_entry": "sample_perm",
        "status": "inferred/gap",
        "residual": {"R-02": "no independent parent contract"},
    },
    "CK-MULTIHIT": {
        "requirement": "FC-MULTIHIT",
        "group": "FG-MULTIHIT",
        "formal": False,
        "scenarios": ["S-MULTIHIT-DUP"],
        "matrix_units": [
            "M-MULTIHIT-INDICATOR",
            "M-MULTIHIT-SUPPRESS",
            "M-MULTIHIT-PERPORT",
        ],
        "sampling_entry": "sample_multihit",
        "status": "inferred/gap",
        "residual": {"R-03": "no independent parent contract", "OBS-MULTIHIT": "per-port attribution unobservable"},
    },
    "CK-PREFETCH": {
        "requirement": "FC-PREFETCH",
        "group": "FG-PREFETCH",
        "formal": False,
        "scenarios": ["S-PREFETCH-CLEAR", "S-PREFETCH-REFRESH"],
        "matrix_units": [
            "M-PREFETCH-PFCLEAR",
            "M-PREFETCH-REFRESH",
            "M-PREFETCH-RETAIN",
        ],
        "sampling_entry": "sample_prefetch",
        "status": "inferred/gap",
        "residual": {"R-04": "no independent parent contract"},
    },
    "CK-FENCEVAR": {
        "requirement": "FC-FENCEVAR",
        "group": "FG-FENCEVAR",
        "formal": False,
        "scenarios": ["S-FENCEVAR-VARIANTS"],
        "matrix_units": [
            "M-FENCEVAR-ADDR",
            "M-FENCEVAR-ID",
            "M-FENCEVAR-VIRT",
            "M-FENCEVAR-TIMING",
        ],
        "sampling_entry": "sample_fencevar",
        "status": "open/gap",
        "residual": {"R-05": "extended sfence rules not confirmed"},
    },
}


def validate_traceability():
    """Consistency check: every CK maps to a declared group and sampling entry.

    Mechanical accounting only; passing does not prove sampling, comparison or
    hardware behavior.
    """
    groups_by_name = {group.name: group for group in ALL_GROUPS}
    expected_ck = {
        "CK-COLD",
        "CK-SECTOR",
        "CK-ID",
        "CK-PAGE",
        "CK-CLEAR",
        "CK-COLLISION",
        "CK-REPLACE",
        "CK-S2XLATE",
        "CK-PERM",
        "CK-MULTIHIT",
        "CK-PREFETCH",
        "CK-FENCEVAR",
    }
    assert set(TRACEABILITY) == expected_ck, "traceability CK set mismatch"
    with open(__file__, "r", encoding="utf-8") as source:
        text = source.read()
    for ck, entry in TRACEABILITY.items():
        assert entry["group"] in groups_by_name, f"missing group for {ck}"
        assert entry["sampling_entry"] in globals(), f"missing sampling entry for {ck}"
        assert SAMPLE_ENTRIES[ck].__name__ == entry["sampling_entry"]
        assert f"\"[{ck}]" in text, f"no cover point association for {ck}"
        if entry["formal"]:
            assert entry["group"] in {group.name for group in FORMAL_GROUPS}
        else:
            assert entry["group"] in {group.name for group in DIAGNOSTIC_GROUPS}
    return True
