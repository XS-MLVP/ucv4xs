"""Functional coverage model for PMPChecker.

Each formal group is a Toffee ``CoverGroupDef`` instantiated with
``capture=True`` (the default) so the ToffeeUT run report aggregates it.
Coverpoint and cross descriptions begin with the design checkpoint IDs
(``CK-*`` from ``docs/spec/design/PMPChecker.md``) they observe.  Every sample
is taken from a real DUT input/output snapshot in the environment; these
definitions declare the bins and the sampling entry points, they do not claim
that any bin has already been hit.
"""

from toffee import Bin, CoverGroupDef, CoverPointDef, CrossDef


REGION_CONFIG_DEF = CoverGroupDef(
    "pmp_region_config",
    (
        CoverPointDef(
            "cfg_a_mode",
            {
                "disable": Bin.values(0),
                "range": Bin.values(1),
                "mask_code2": Bin.values(2),
                "mask_code3": Bin.values(3),
            },
            description=(
                "[CK-REGION-DISABLE, CK-REGION-RANGE, CK-REGION-MASK] "
                "实际激励中目标表项的 cfg_a 编码（0=禁用, 1=区间, 2/3=掩码）"
            ),
        ),
    ),
    description="FG-MATCH/COV-REGION：候选配置编码（观察 io_check_env_*_cfg_a）",
)

REGION_RANGE_DEF = CoverGroupDef(
    "pmp_region_range",
    (
        CoverPointDef(
            "range_case",
            {
                "first_item_zero_lower": Bin.values("first_item_zero_lower"),
                "lower_inclusive_hit": Bin.values("lower_inclusive_hit"),
                "upper_exclusive_miss": Bin.values("upper_exclusive_miss"),
                "empty_inverted": Bin.values("empty_inverted"),
                "empty_equal": Bin.values("empty_equal"),
                "disabled_prev_lower": Bin.values("disabled_prev_lower"),
            },
            description=(
                "[CK-REGION-RANGE, CK-REGION-DISABLE] "
                "实际稳定输入组的区间端点、空区间与禁用前项下界分类（按输入地址与表项地址计算）"
            ),
        ),
    ),
    description="FG-MATCH/COV-REGION：cfg_a=1 区间命中边界与禁用前项下界",
)

REGION_MASK_DEF = CoverGroupDef(
    "pmp_region_mask",
    (
        CoverPointDef(
            "mask_case",
            {
                "partial_match": Bin.values("partial_match"),
                "partial_nomatch": Bin.values("partial_nomatch"),
                "code2_match": Bin.values("code2_match"),
                "code3_match": Bin.values("code3_match"),
                "allones_match": Bin.values("allones_match"),
                "item_low10_ignored": Bin.values("item_low10_ignored"),
                "req_low12_compared": Bin.values("req_low12_compared"),
                "req_low12_masked": Bin.values("req_low12_masked"),
            },
            description=(
                "[CK-REGION-MASK] "
                "实际稳定输入组按 (A & ~mask)==(B & ~mask) 分类的掩码匹配情形（实际激励）"
            ),
        ),
    ),
    description="FG-MATCH/COV-REGION：cfg_a=2/3 掩码匹配及地址低位语义",
)

REGION_PRIORITY_DEF = CoverGroupDef(
    "pmp_region_priority",
    (
        CoverPointDef(
            "priority_case",
            {
                "min_index_first_reject": Bin.values("min_index_first_reject"),
                "min_index_later": Bin.values("min_index_later"),
                "first_item_index0": Bin.values("first_item_index0"),
                "last_item_index31": Bin.values("last_item_index31"),
                "cross_table_diff_index": Bin.values("cross_table_diff_index"),
                "no_hit_default": Bin.values("no_hit_default"),
                "hlock_not_merged": Bin.values("hlock_not_merged"),
            },
            description=(
                "[CK-REGION-PRIORITY] "
                "实际稳定输入组按逐项扫描结果分类的表内最小索引、首末项、双表独立、空选默认与锁旁路情形"
            ),
        ),
    ),
    description="FG-MATCH/COV-REGION：两表最小索引优先、空选默认与 H×锁交叉",
)

WINDOW_GATE_DEF = CoverGroupDef(
    "pmp_window_gate",
    (
        CoverPointDef(
            "window_addr",
            {
                "below": Bin.values("below"),
                "in_low": Bin.values("in_low"),
                "in_high": Bin.values("in_high"),
                "above": Bin.values("above"),
            },
            description=(
                "[CK-WINDOW] "
                "实际请求地址相对调试窗口 [0x38020000, 0x38021000) 的四端点位置（实际激励）"
            ),
        ),
        CoverPointDef(
            "debug",
            {
                "debug0": Bin.values(0),
                "debug1": Bin.values(1),
            },
            description="[CK-WINDOW] 实际 io_check_env_debug 电平（实际激励）",
        ),
    ),
    (
        CrossDef(
            "window_addr_x_debug",
            ("window_addr", "debug"),
            description=(
                "[CK-WINDOW] "
                "COV-REGION 要求：窗口四地址位置 × debug 两值的八组端点见证（实际激励）"
            ),
        ),
    ),
    description="FG-MATCH/COV-REGION：调试窗口四地址 × debug 门控",
)

PERMISSION_PMP_DEF = CoverGroupDef(
    "pmp_permission_pmp",
    (
        CoverPointDef(
            "mode",
            {
                "mode00": Bin.values(0),
                "mode01": Bin.values(1),
                "mode10": Bin.values(2),
                "mode11": Bin.values(3),
            },
            description="[CK-PMP-PERM] 实际 io_check_env_mode[1:0] 四种取值（实际激励）",
        ),
        CoverPointDef(
            "pmp_case",
            {
                "bypass_l0_h1": Bin.values("bypass_l0_h1"),
                "lock_l1_h1": Bin.values("lock_l1_h1"),
                "mode0_0": Bin.values("mode0_0"),
                "mode0_1": Bin.values("mode0_1"),
                "pmp_miss": Bin.values("pmp_miss"),
                "bypass_not_pma": Bin.values("bypass_not_pma"),
            },
            description=(
                "[CK-PMP-PERM] "
                "DUT 实测/比较快照中的 PMP 旁路、锁定、mode[0] 无关、未命中默认与不绕过 PMA 情形"
            ),
        ),
        CoverPointDef(
            "mode_h",
            {
                "h0": Bin.values(0),
                "h1": Bin.values(1),
            },
            description="[CK-PMP-PERM] 实际 io_check_env_mode[1]（H）取值（实际激励）",
        ),
        CoverPointDef(
            "cfg_l",
            {
                "l0": Bin.values(0),
                "l1": Bin.values(1),
            },
            description="[CK-PMP-PERM] 实际选中/目标 PMP 表项的 cfg_l 取值（实际激励）",
        ),
    ),
    (
        CrossDef(
            "mode_h_x_cfg_l",
            ("mode_h", "cfg_l"),
            description=(
                "[CK-PMP-PERM] "
                "COV-REGION 要求：H × 锁定位四种交叉（实际激励与比较快照）"
            ),
        ),
    ),
    description="FG-PERMISSION/COV-REGION：PMP 权限旁路、未命中默认与 H×锁",
)

PERMISSION_PMA_DEF = CoverGroupDef(
    "pmp_permission_pma",
    (
        CoverPointDef(
            "pma_r",
            {"zero": Bin.values(0), "one": Bin.values(1)},
            description="[CK-PMA-ATTR] DUT 实测快照中选中 PMA 项 r 属性（实际观察）",
        ),
        CoverPointDef(
            "pma_w",
            {"zero": Bin.values(0), "one": Bin.values(1)},
            description="[CK-PMA-ATTR] DUT 实测快照中选中 PMA 项 w 属性（实际观察）",
        ),
        CoverPointDef(
            "pma_x",
            {"zero": Bin.values(0), "one": Bin.values(1)},
            description="[CK-PMA-ATTR] DUT 实测快照中选中 PMA 项 x 属性（实际观察）",
        ),
        CoverPointDef(
            "pma_c",
            {"zero": Bin.values(0), "one": Bin.values(1)},
            description="[CK-PMA-ATTR] DUT 实测快照中选中 PMA 项 c 属性（实际观察）",
        ),
        CoverPointDef(
            "pma_t",
            {"zero": Bin.values(0), "one": Bin.values(1)},
            description="[CK-PMA-ATTR] DUT 实测快照中选中 PMA 项 atomic 属性（实际观察）",
        ),
        CoverPointDef(
            "pmp_pma_cross",
            {
                "pmp_hit_pma_hit": Bin.values("pmp_hit_pma_hit"),
                "pmp_hit_pma_miss": Bin.values("pmp_hit_pma_miss"),
                "pmp_miss_pma_hit": Bin.values("pmp_miss_pma_hit"),
                "pmp_miss_pma_miss": Bin.values("pmp_miss_pma_miss"),
            },
            description="[CK-PMA-ATTR] DUT 实测快照中两表命中/未命中四种交叉（实际观察）",
        ),
        CoverPointDef(
            "attr_persist",
            {
                "cmd_rejected_attr_kept": Bin.values("cmd_rejected_attr_kept"),
                "allowed_attr": Bin.values("allowed_attr"),
            },
            description=(
                "[CK-PMA-ATTR] "
                "比较事件中 mmio/atomic 在命令拒绝时仍保留以及与命令无关的情形"
            ),
        ),
    ),
    (
        CrossDef(
            "pma_attr_x",
            ("pma_r", "pma_w", "pma_x", "pma_c", "pma_t"),
            description=(
                "[CK-PMA-ATTR] "
                "PMA r/w/x/c/atomic 五位全 32 组合（实际激励与实测快照）"
            ),
        ),
    ),
    description="FG-PERMISSION/COV-REGION：PMA 属性选取、逐位相与与属性保留",
)

RESPONSE_CMD_DEF = CoverGroupDef(
    "pmp_response_cmd",
    (
        CoverPointDef(
            "cmd",
            {f"cmd_{value}": Bin.values(value) for value in range(8)},
            description="[CK-CMD-DECODE] 实际 io_req_bits_cmd 全部 8 种编码（实际激励）",
        ),
        CoverPointDef(
            "rwxct",
            {f"rwxct_{value:02d}": Bin.values(value) for value in range(32)},
            description=(
                "[CK-CMD-DECODE] "
                "由同一稳定输入组推导的 R/W/X/C/T 五位组合（实际激励与独立预期快照）"
            ),
        ),
        CoverPointDef(
            "cmd_case",
            {
                "cmd3_no_reject": Bin.values("cmd3_no_reject"),
                "unselected_zero": Bin.values("unselected_zero"),
                "normal_t0": Bin.values("normal_t0"),
                "atomic_t0_reject": Bin.values("atomic_t0_reject"),
                "cmd7_dual_reject": Bin.values("cmd7_dual_reject"),
            },
            description=(
                "[CK-CMD-DECODE] "
                "DUT 实测/比较快照中的命令 3 特例、未选中位恒零、普通命令 T=0、原子 T=0 拒绝与命令 7 双拒绝"
            ),
        ),
    ),
    (
        CrossDef(
            "rwxct_x_cmd",
            ("rwxct", "cmd"),
            description=(
                "[CK-CMD-DECODE] "
                "COV-CMD 要求：R/W/X/C/T 32 组合 × 命令 0..7 共 256 组（实际激励与独立预期）"
            ),
        ),
    ),
    description="FG-RESPONSE/COV-CMD：命令 0..7 译码与 R/W/X/C/T×命令 256 组",
)

COMBINATIONAL_DEF = CoverGroupDef(
    "pmp_combinational",
    (
        CoverPointDef(
            "comb_case",
            {
                "single_address_change": Bin.values("single_address_change"),
                "single_cmd_change": Bin.values("single_cmd_change"),
                "single_entry_change": Bin.values("single_entry_change"),
                "single_mode_change": Bin.values("single_mode_change"),
                "single_debug_change": Bin.values("single_debug_change"),
                "repeat_group": Bin.values("repeat_group"),
                "no_history_after_change": Bin.values("no_history_after_change"),
            },
            description=(
                "[CK-COMBINATIONAL] "
                "实际连续稳定输入组的单输入变化、重复输入组与无历史重算分类（实际激励与实测快照）"
            ),
        ),
    ),
    description="FG-COMBINATIONAL/COV-REGION：组合重算、重复一致与无历史残留",
)


REGION_CONFIG = REGION_CONFIG_DEF.instantiate("pmpchecker.match.region_config")
REGION_RANGE = REGION_RANGE_DEF.instantiate("pmpchecker.match.region_range")
REGION_MASK = REGION_MASK_DEF.instantiate("pmpchecker.match.region_mask")
REGION_PRIORITY = REGION_PRIORITY_DEF.instantiate("pmpchecker.match.region_priority")
WINDOW_GATE = WINDOW_GATE_DEF.instantiate("pmpchecker.match.window_gate")
PERMISSION_PMP = PERMISSION_PMP_DEF.instantiate("pmpchecker.permission.pmp")
PERMISSION_PMA = PERMISSION_PMA_DEF.instantiate("pmpchecker.permission.pma")
RESPONSE_CMD = RESPONSE_CMD_DEF.instantiate("pmpchecker.response.cmd")
COMBINATIONAL = COMBINATIONAL_DEF.instantiate("pmpchecker.combinational")

FORMAL_GROUPS = {
    "pmpchecker.match.region_config": REGION_CONFIG,
    "pmpchecker.match.region_range": REGION_RANGE,
    "pmpchecker.match.region_mask": REGION_MASK,
    "pmpchecker.match.region_priority": REGION_PRIORITY,
    "pmpchecker.match.window_gate": WINDOW_GATE,
    "pmpchecker.permission.pmp": PERMISSION_PMP,
    "pmpchecker.permission.pma": PERMISSION_PMA,
    "pmpchecker.response.cmd": RESPONSE_CMD,
    "pmpchecker.combinational": COMBINATIONAL,
}


def sample_region_config(cfg_a_mode, *, metadata=None, details=False):
    """Sample the cfg_a encoding of the table entry exercised by the real DUT input snapshot."""
    return REGION_CONFIG.sample(
        {"cfg_a_mode": cfg_a_mode}, metadata=metadata, details=details
    )


def sample_region_range(range_case, *, metadata=None, details=False):
    """Sample the range-boundary classification derived from the real stable DUT input group."""
    return REGION_RANGE.sample(
        {"range_case": range_case}, metadata=metadata, details=details
    )


def sample_region_mask(mask_case, *, metadata=None, details=False):
    """Sample the mask-match classification derived from the real stable DUT input group."""
    return REGION_MASK.sample(
        {"mask_case": mask_case}, metadata=metadata, details=details
    )


def sample_region_priority(priority_case, *, metadata=None, details=False):
    """Sample the priority classification derived from the real stable DUT input group."""
    return REGION_PRIORITY.sample(
        {"priority_case": priority_case}, metadata=metadata, details=details
    )


def sample_window_gate(window_addr, debug, *, metadata=None, details=False):
    """Sample the real request-address window position and io_check_env_debug level."""
    return WINDOW_GATE.sample(
        {"window_addr": window_addr, "debug": debug},
        metadata=metadata,
        details=details,
    )


def sample_permission_pmp(
    mode, pmp_case, mode_h, cfg_l, *, metadata=None, details=False
):
    """Sample real mode/cfg_l inputs and the PMP permission classification of the DUT snapshot."""
    return PERMISSION_PMP.sample(
        {
            "mode": mode,
            "pmp_case": pmp_case,
            "mode_h": mode_h,
            "cfg_l": cfg_l,
        },
        metadata=metadata,
        details=details,
    )


def sample_permission_pma(
    pma_r,
    pma_w,
    pma_x,
    pma_c,
    pma_t,
    pmp_pma_cross,
    attr_persist,
    *,
    metadata=None,
    details=False,
):
    """Sample real PMA attributes and the DUT snapshot cross/persistence classification."""
    return PERMISSION_PMA.sample(
        {
            "pma_r": pma_r,
            "pma_w": pma_w,
            "pma_x": pma_x,
            "pma_c": pma_c,
            "pma_t": pma_t,
            "pmp_pma_cross": pmp_pma_cross,
            "attr_persist": attr_persist,
        },
        metadata=metadata,
        details=details,
    )


def sample_response_cmd(cmd, rwxct, cmd_case, *, metadata=None, details=False):
    """Sample real cmd and R/W/X/C/T inputs and the command-decode comparison classification."""
    return RESPONSE_CMD.sample(
        {"cmd": cmd, "rwxct": rwxct, "cmd_case": cmd_case},
        metadata=metadata,
        details=details,
    )


def sample_combinational(comb_case, *, metadata=None, details=False):
    """Sample the single-input-change/repeat classification of consecutive real DUT input groups."""
    return COMBINATIONAL.sample(
        {"comb_case": comb_case}, metadata=metadata, details=details
    )


SAMPLERS = {
    "pmpchecker.match.region_config": sample_region_config,
    "pmpchecker.match.region_range": sample_region_range,
    "pmpchecker.match.region_mask": sample_region_mask,
    "pmpchecker.match.region_priority": sample_region_priority,
    "pmpchecker.match.window_gate": sample_window_gate,
    "pmpchecker.permission.pmp": sample_permission_pmp,
    "pmpchecker.permission.pma": sample_permission_pma,
    "pmpchecker.response.cmd": sample_response_cmd,
    "pmpchecker.combinational": sample_combinational,
}

CK_GROUPS = {
    "CK-REGION-DISABLE": ("pmpchecker.match.region_config", "pmpchecker.match.region_range"),
    "CK-REGION-RANGE": ("pmpchecker.match.region_config", "pmpchecker.match.region_range"),
    "CK-REGION-MASK": ("pmpchecker.match.region_config", "pmpchecker.match.region_mask"),
    "CK-REGION-PRIORITY": ("pmpchecker.match.region_priority",),
    "CK-WINDOW": ("pmpchecker.match.window_gate",),
    "CK-PMP-PERM": ("pmpchecker.permission.pmp",),
    "CK-PMA-ATTR": ("pmpchecker.permission.pma",),
    "CK-CMD-DECODE": ("pmpchecker.response.cmd",),
    "CK-COMBINATIONAL": ("pmpchecker.combinational",),
}


__all__ = [
    "FORMAL_GROUPS",
    "SAMPLERS",
    "CK_GROUPS",
    "sample_region_config",
    "sample_region_range",
    "sample_region_mask",
    "sample_region_priority",
    "sample_window_gate",
    "sample_permission_pmp",
    "sample_permission_pma",
    "sample_response_cmd",
    "sample_combinational",
]
