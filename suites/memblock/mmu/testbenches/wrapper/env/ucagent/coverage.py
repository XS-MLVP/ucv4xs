"""Functional coverage model for TlbStorageWrapper.

Design coverage IDs map to confirmed requirements and checkpoints:
- COV_READ  <- FC_READ / CK_READ, plus CK_ENV read-sampling timing
- COV_WAY   <- FC_FILL / CK_FILL, FC_FILL / CK_PAIR, FC_TREE / CK_TREE
- COV_FAULT <- FC_REJECT / CK_REJECT
- COV_FENCE <- FC_FENCE / CK_FENCE

FC_ENV_PROTOCOL / CK_ENV_PROTOCOL remains open (OPEN-ENV-01) and is intentionally
not modelled as a formal hit requirement.

Sampling is transaction-level: the monitor/consumer that already owns the
immutable snapshot and independent comparison calls ``TlbCoverage.sample_*``
with the observed event fields. Only events that were actually observed and
checked are sampled. Each group has one sampling entry in this module.
"""

from toffee import Bin, CoverGroupDef, CoverPointDef, CrossDef, Iff

COV_READ_DEF = CoverGroupDef(
    "COV_READ",
    (
        CoverPointDef(
            "timing_event",
            {
                "valid_read_sampled": Bin.values(0),
                "response_compared_next_cycle": Bin.values(1),
                "idle_cycle_observed": Bin.values(2),
            },
            description="[CK-ENV, CK-READ] 上升沿采样有效读、紧邻下一拍完成响应比较与空拍不产生新响应的事务事件",
        ),
        CoverPointDef(
            "mode",
            {
                "mode0": Bin.values(0),
                "mode1": Bin.values(1),
                "mode2": Bin.values(2),
                "mode3": Bin.values(3),
            },
            iff=Iff.equals("read_valid", 1),
            description="[CK-READ] 前拍有效读的 s2xlate 模式 0-3 实测快照与独立模型比较",
        ),
        CoverPointDef(
            "hit",
            {"miss": Bin.values(0), "hit": Bin.values(1)},
            iff=Iff.equals("read_valid", 1),
            description="[CK-READ] 有效读次拍 io_r_resp_0_bits_hit 与独立逐路模型比较结果",
        ),
        CoverPointDef(
            "level",
            {
                "level0": Bin.values(0),
                "level1": Bin.values(1),
                "level2": Bin.values(2),
                "level3": Bin.values(3),
            },
            iff=Iff.equals("read_hit", 1),
            description="[CK-READ] 命中项级别 0-3，核对忽略位段与 PPN 低段替换规则",
        ),
        CoverPointDef(
            "entry_n",
            {"normal": Bin.values(0), "n_page": Bin.values(1)},
            iff=Iff.equals("read_hit", 1),
            description="[CK-READ] 命中项 N 页标志与零级 N 位段 8:4 比较规则",
        ),
        CoverPointDef(
            "sector",
            {
                "sector0": Bin.values(0),
                "sector1": Bin.values(1),
                "sector2": Bin.values(2),
                "sector3": Bin.values(3),
                "sector4": Bin.values(4),
                "sector5": Bin.values(5),
                "sector6": Bin.values(6),
                "sector7": Bin.values(7),
            },
            iff=Iff.equals("read_hit", 1),
            description="[CK-READ] 命中项 vpn[2:0] 扇区索引 0-7 与 valididx/ppn_low 选择核对",
        ),
        CoverPointDef(
            "context_outcome",
            {
                "asid_match": Bin.values(0),
                "asid_mismatch": Bin.values(1),
                "asid_global_exempt": Bin.values(2),
                "vmid_mismatch": Bin.values(3),
                "mode2_asid_exempt": Bin.values(4),
            },
            iff=Iff.equals("read_valid", 1),
            description="[CK-READ] 上下文匹配结果：ASID 相等/失配、全局位豁免、14 位 VMID 零扩展失配、模式 2 ASID 豁免",
        ),
        CoverPointDef(
            "ppn_splice",
            {
                "level1_low9": Bin.values(0),
                "level2_low18": Bin.values(1),
                "level3_low27": Bin.values(2),
                "level0_n_low4": Bin.values(3),
                "sector_low3": Bin.values(4),
            },
            iff=Iff.equals("read_hit", 1),
            description="[CK-READ] 命中响应 PPN 低段替换规则：级别 1/2/3、零级 N 页四位、普通页扇区三位",
        ),
        CoverPointDef(
            "pteidx_gate",
            {
                "not_required": Bin.values(0),
                "required_set": Bin.values(1),
                "required_unset_miss": Bin.values(2),
            },
            iff=Iff.equals("read_valid", 1),
            description="[CK-READ] 模式 2/3 零级非 N 页 PTE 索引门控：不适用、置位命中、未置位失配",
        ),
        CoverPointDef(
            "empty_stale",
            {
                "empty_table_read": Bin.values(0),
                "idle_after_read": Bin.values(1),
                "context_changed_no_read": Bin.values(2),
            },
            iff=Iff.equals("stale_active", 1),
            description="[CK-READ] 空表有效读失配、有效读后空拍及空拍改变 vpn/上下文后的残留历史观察",
        ),
    ),
    (
        CrossDef(
            "mode_x_hit",
            ("mode", "hit"),
            iff=Iff.equals("read_valid", 1),
            description="[CK-READ] 模式 0-3 × 命中/失配交叉",
        ),
    ),
    description="COV-READ 对应 FC-READ 匹配与译文输出及 FC-ENV 读采样时序；采样入口为 TlbCoverage.sample_read，观察事件为 monitor 捕获的 io_r_req_0_valid 与次拍 io_r_resp_0_bits_* 快照。",
)

COV_WAY_DEF = CoverGroupDef(
    "COV_WAY",
    (
        CoverPointDef(
            "write_mode",
            {
                "mode0": Bin.values(0),
                "mode1": Bin.values(1),
                "mode2": Bin.values(2),
                "mode3": Bin.values(3),
            },
            description="[CK-FILL] 回填输入 s2xlate 模式 0-3 的两阶段字段选择",
        ),
        CoverPointDef(
            "write_level",
            {
                "level0": Bin.values(0),
                "level1": Bin.values(1),
                "level2": Bin.values(2),
                "level3": Bin.values(3),
            },
            description="[CK-FILL] 回填项级别 0-3 与模式 3 联合级别选择",
        ),
        CoverPointDef(
            "write_n",
            {"normal": Bin.values(0), "n_page": Bin.values(1)},
            description="[CK-FILL] 回填项 N 页标志与联合 N 规则",
        ),
        CoverPointDef(
            "sector_force",
            {"from_write_valididx": Bin.values(0), "forced_all_valid": Bin.values(1)},
            description="[CK-FILL] 非零级或 N 页强制八扇区有效与模式 2 独热索引写入",
        ),
        CoverPointDef(
            "way_index",
            {
                "way_00": Bin.values(0),
                "way_01": Bin.values(1),
                "way_02": Bin.values(2),
                "way_03": Bin.values(3),
                "way_04": Bin.values(4),
                "way_05": Bin.values(5),
                "way_06": Bin.values(6),
                "way_07": Bin.values(7),
                "way_08": Bin.values(8),
                "way_09": Bin.values(9),
                "way_10": Bin.values(10),
                "way_11": Bin.values(11),
                "way_12": Bin.values(12),
                "way_13": Bin.values(13),
                "way_14": Bin.values(14),
                "way_15": Bin.values(15),
                "way_16": Bin.values(16),
                "way_17": Bin.values(17),
                "way_18": Bin.values(18),
                "way_19": Bin.values(19),
                "way_20": Bin.values(20),
                "way_21": Bin.values(21),
                "way_22": Bin.values(22),
                "way_23": Bin.values(23),
                "way_24": Bin.values(24),
                "way_25": Bin.values(25),
                "way_26": Bin.values(26),
                "way_27": Bin.values(27),
                "way_28": Bin.values(28),
                "way_29": Bin.values(29),
                "way_30": Bin.values(30),
                "way_31": Bin.values(31),
                "way_32": Bin.values(32),
                "way_33": Bin.values(33),
                "way_34": Bin.values(34),
                "way_35": Bin.values(35),
                "way_36": Bin.values(36),
                "way_37": Bin.values(37),
                "way_38": Bin.values(38),
                "way_39": Bin.values(39),
                "way_40": Bin.values(40),
                "way_41": Bin.values(41),
                "way_42": Bin.values(42),
                "way_43": Bin.values(43),
                "way_44": Bin.values(44),
                "way_45": Bin.values(45),
                "way_46": Bin.values(46),
                "way_47": Bin.values(47),
            },
            description="[CK-FILL] 替换树选中的物理路 0-47；由写后存活页身份探测间接观察",
        ),
        CoverPointDef(
            "fill_pattern",
            {
                "continuous_reuse": Bin.values(0),
                "spaced": Bin.values(1),
                "full_table_replace": Bin.values(2),
            },
            description="[CK-FILL, CK-PAIR, CK-TREE] 连续写重用、间隔写换路与满表继续替换的存活集合模式",
        ),
        CoverPointDef(
            "concurrent_read",
            {
                "none": Bin.values(0),
                "same_way": Bin.values(1),
                "other_way": Bin.values(2),
            },
            description="[CK-FILL] 同拍读目标与写路同路或异路；写路屏蔽且不旁路新值",
        ),
        CoverPointDef(
            "pair_reuse",
            {
                "first_write": Bin.values(0),
                "second_write_same_way": Bin.values(1),
                "first_page_miss": Bin.values(2),
                "second_page_hit": Bin.values(3),
            },
            iff=Iff.equals("pair_active", 1),
            description="[CK-PAIR] 静默复位后连续两写落同路、前页失配与后页命中的逐拍观察",
        ),
        CoverPointDef(
            "tree_touch",
            {
                "write_touch": Bin.values(0),
                "hit_touch": Bin.values(1),
                "write_touch_over_hit_touch": Bin.values(2),
                "no_touch": Bin.values(3),
            },
            iff=Iff.equals("tree_active", 1),
            description="[CK-TREE] 写触碰、命中触碰、写触碰优先于命中触碰及无触碰；逐位叶序不在本点",
        ),
        CoverPointDef(
            "tree_pattern",
            {
                "continuous_write": Bin.values(0),
                "spaced_write": Bin.values(1),
                "touch_then_refill": Bin.values(2),
            },
            iff=Iff.equals("tree_active", 1),
            description="[CK-TREE] 复位后连续写、间隔写与触碰后继续回填的可观察选路轮次",
        ),
    ),
    (
        CrossDef(
            "fill_pattern_x_concurrent",
            ("fill_pattern", "concurrent_read"),
            description="[CK-FILL] 填充/替换模式 × 同异路并读交叉",
        ),
    ),
    description="COV-WAY 对应 FC-FILL 回填写入与替换以及 FC-TREE 可观察选路、CK-FILL/CK-PAIR/CK-TREE；采样入口为 TlbCoverage.sample_way，观察事件为写沿与同拍读的事务快照及写后存活页探测。",
)

COV_FAULT_DEF = CoverGroupDef(
    "COV_FAULT",
    (
        CoverPointDef(
            "pf_source",
            {
                "s1_pf": Bin.values(0),
                "s2_gpf": Bin.values(1),
                "af_only": Bin.values(2),
                "no_fault": Bin.values(3),
            },
            iff=Iff.equals("write_event", 1),
            description="[CK-REJECT] 故障来源：模式非 2 第一阶 PF、模式 2/3 第二阶 GPF、仅 AF、无故障",
        ),
        CoverPointDef(
            "prefetch_source",
            {"non_prefetch": Bin.values(0), "hw_prefetch": Bin.values(1)},
            iff=Iff.equals("write_event", 1),
            description="[CK-REJECT] 回填来源 fromHwPrefetch 与故障集合相交自动拒绝",
        ),
        CoverPointDef(
            "refresh_switch",
            {"disabled": Bin.values(0), "enabled": Bin.values(1)},
            iff=Iff.equals("write_event", 1),
            description="[CK-REJECT] pfRefresh_enable 开关与 io_pfClear 清错组合",
        ),
        CoverPointDef(
            "reject_event",
            {
                "duplicate_conflict": Bin.values(0),
                "conflict_cleared_recheck": Bin.values(1),
                "parallel_read_mask": Bin.values(2),
                "single_fault_reject_no_conflict": Bin.values(3),
                "idle_no_conflict": Bin.values(4),
                "prefetch_auto_reject": Bin.values(5),
                "pf_clear_recheck": Bin.values(6),
                "write_same_way_clear_exempt": Bin.values(7),
            },
            iff=Iff.equals("reject_active", 1),
            description="[CK-REJECT] 重复匹配冲突、清除后重查、并行新读掩码、单路拒绝不报冲突、空拍不报冲突、预取自动拒绝、清错重查与写同路豁免",
        ),
    ),
    (
        CrossDef(
            "pf_source_x_refresh",
            ("pf_source", "refresh_switch"),
            iff=Iff.equals("write_event", 1),
            description="[CK-REJECT] 故障来源 × 刷新开关交叉",
        ),
        CrossDef(
            "pf_source_x_prefetch",
            ("pf_source", "prefetch_source"),
            iff=Iff.equals("write_event", 1),
            description="[CK-REJECT] 故障来源 × 预取来源交叉",
        ),
    ),
    description="COV-FAULT 对应 FC-REJECT 故障集合、重复匹配冲突、清除与拒绝；采样入口为 TlbCoverage.sample_fault，观察事件为写/清错/有效读及冲突响应拍的真实事务快照与重查结果。",
)

COV_FENCE_DEF = CoverGroupDef(
    "COV_FENCE",
    (
        CoverPointDef(
            "fence_type",
            {
                "normal": Bin.values(0),
                "hv": Bin.values(1),
                "hg": Bin.values(2),
                "reset": Bin.values(3),
            },
            description="[CK-FENCE] 普通、HV、HG 栅栏与异步复位事件",
        ),
        CoverPointDef(
            "address_mode",
            {
                "address_compared": Bin.values(0),
                "address_ignored_rs1": Bin.values(1),
                "address_ignored_fencevirt": Bin.values(2),
                "address_ignored_bme_not_cmode": Bin.values(3),
            },
            iff=Iff.equals("fence_type", 0),
            description="[CK-FENCE] 普通栅栏地址比较与 rs1、fenceVirt、BME 且非 CMODE 忽略地址条件",
        ),
        CoverPointDef(
            "rs2_filter",
            {"rs2_match_all": Bin.values(0), "rs2_filter_id": Bin.values(1)},
            iff=Iff.equals("fence_active", 1),
            description="[CK-FENCE] rs2=1 不限标识与 rs2=0 按 ASID/VMID 及全局位过滤",
        ),
        CoverPointDef(
            "entry_mode",
            {
                "mode0": Bin.values(0),
                "mode1": Bin.values(1),
                "mode2": Bin.values(2),
                "mode3": Bin.values(3),
            },
            iff=Iff.equals("fence_active", 1),
            description="[CK-FENCE] 栅栏范围内受影响或重查项的模式 0-3 分布",
        ),
        CoverPointDef(
            "global_state",
            {"non_global_only": Bin.values(0), "global_present": Bin.values(1)},
            iff=Iff.equals("fence_active", 1),
            description="[CK-FENCE] 重查项全局位 perm_g=0/1 分布与过滤观察",
        ),
        CoverPointDef(
            "concurrent_write",
            {
                "no_write": Bin.values(0),
                "write_valid_way": Bin.values(1),
                "write_invalid_way": Bin.values(2),
            },
            iff=Iff.equals("fence_active", 1),
            description="[CK-FENCE] 栅栏同沿无写、写有效路、写无效路；并写按旧有效判存活",
        ),
        CoverPointDef(
            "reset_recovery",
            {
                "async_reset_clear_valid": Bin.values(0),
                "old_page_miss_after_reset": Bin.values(1),
                "new_page_hit_after_reset": Bin.values(2),
            },
            iff=Iff.equals("fence_type", 3),
            description="[CK-FENCE] 异步复位清 48 路有效与替换树后，静默释放时旧页失配、新回填页命中的重建观察",
        ),
    ),
    (
        CrossDef(
            "fence_type_x_write_x_global",
            ("fence_type", "concurrent_write", "global_state"),
            include=(
                ("normal", "no_write", "non_global_only"),
                ("normal", "no_write", "global_present"),
                ("normal", "write_valid_way", "non_global_only"),
                ("normal", "write_valid_way", "global_present"),
                ("normal", "write_invalid_way", "non_global_only"),
                ("normal", "write_invalid_way", "global_present"),
                ("hv", "no_write", "non_global_only"),
                ("hv", "no_write", "global_present"),
                ("hv", "write_valid_way", "non_global_only"),
                ("hv", "write_valid_way", "global_present"),
                ("hv", "write_invalid_way", "non_global_only"),
                ("hv", "write_invalid_way", "global_present"),
                ("hg", "no_write", "non_global_only"),
                ("hg", "no_write", "global_present"),
                ("hg", "write_valid_way", "non_global_only"),
                ("hg", "write_valid_way", "global_present"),
                ("hg", "write_invalid_way", "non_global_only"),
                ("hg", "write_invalid_way", "global_present"),
            ),
            iff=Iff.equals("fence_active", 1),
            description="[CK-FENCE] 栅栏类型（普通/HV/HG）× 并写情况 × 全局位交叉；复位静默事件不并入交叉",
        ),
    ),
    description="COV-FENCE 对应 FC-FENCE 栅栏失效与复位恢复；采样入口为 TlbCoverage.sample_fence，观察事件为 io_sfence_*、io_w_*、io_pfClear 与 reset 采样沿快照及后续重查存活集合。",
)

_READ_DEFAULTS = {
    "timing_event": 2,
    "read_valid": 0,
    "read_hit": 0,
    "stale_active": 0,
    "mode": 0,
    "hit": 0,
    "level": 0,
    "entry_n": 0,
    "sector": 0,
    "context_outcome": 0,
    "ppn_splice": 0,
    "pteidx_gate": 0,
    "empty_stale": 0,
}

_WAY_DEFAULTS = {
    "write_mode": 0,
    "write_level": 0,
    "write_n": 0,
    "sector_force": 0,
    "way_index": 0,
    "fill_pattern": 0,
    "concurrent_read": 0,
    "pair_active": 0,
    "tree_active": 0,
    "pair_reuse": 0,
    "tree_touch": 0,
    "tree_pattern": 0,
}

_FENCE_DEFAULTS = {
    "fence_type": 0,
    "fence_active": 0,
    "address_mode": 0,
    "rs2_filter": 0,
    "entry_mode": 0,
    "global_state": 0,
    "concurrent_write": 0,
    "reset_recovery": 0,
}

_FAULT_DEFAULTS = {
    "pf_source": 3,
    "prefetch_source": 0,
    "refresh_switch": 0,
    "write_event": 0,
    "reject_event": 4,
    "reject_active": 0,
}

SAMPLING_ENTRIES = {
    "TlbStorageWrapper.cov_read": {
        "entry": "TlbCoverage.sample_read",
        "observation": "monitor/consumer 在有效读沿记录 io_r_req_0_* 与次拍 io_r_resp_0_bits_* 快照，独立比较后采样",
        "checkpoints": ["CK-ENV", "CK-READ"],
    },
    "TlbStorageWrapper.cov_way": {
        "entry": "TlbCoverage.sample_way",
        "observation": "写沿/同拍读快照与写后存活页身份探测，在独立存活集合比较后采样",
        "checkpoints": ["CK-FILL", "CK-PAIR", "CK-TREE"],
    },
    "TlbStorageWrapper.cov_fault": {
        "entry": "TlbCoverage.sample_fault",
        "observation": "写/清错/有效读事务快照、冲突响应拍与重查结果，在独立拒绝模型比较后采样",
        "checkpoints": ["CK-REJECT"],
    },
    "TlbStorageWrapper.cov_fence": {
        "entry": "TlbCoverage.sample_fence",
        "observation": "栅栏/并写/复位采样沿快照与后续重查存活集合，在独立集合模型比较后采样",
        "checkpoints": ["CK-FENCE"],
    },
}


class TlbCoverage:
    """Instantiate the four formal groups and expose their sampling entries."""

    def __init__(self):
        self.cov_read = COV_READ_DEF.instantiate("TlbStorageWrapper.cov_read")
        self.cov_way = COV_WAY_DEF.instantiate("TlbStorageWrapper.cov_way")
        self.cov_fault = COV_FAULT_DEF.instantiate("TlbStorageWrapper.cov_fault")
        self.cov_fence = COV_FENCE_DEF.instantiate("TlbStorageWrapper.cov_fence")
        self.groups = (self.cov_read, self.cov_way, self.cov_fault, self.cov_fence)

    def sample_read(self, record):
        data = dict(_READ_DEFAULTS)
        data.update(record)
        return self.cov_read.sample(data)

    def sample_way(self, record):
        data = dict(_WAY_DEFAULTS)
        data.update(record)
        return self.cov_way.sample(data)

    def sample_fault(self, record):
        data = dict(_FAULT_DEFAULTS)
        data.update(record)
        return self.cov_fault.sample(data)

    def sample_fence(self, record):
        data = dict(_FENCE_DEFAULTS)
        data.update(record)
        return self.cov_fence.sample(data)


def build_coverage():
    """Return one fresh set of formal coverage groups for a test execution."""
    return TlbCoverage()
