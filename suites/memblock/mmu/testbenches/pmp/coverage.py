from toffee import Bin, CoverGroupDef, CoverPointDef, CrossDef

COV_WRITE_DECODE_DEF = CoverGroupDef(
    "pmp_write_decode",
    (
        CoverPointDef(
            "csr_addr",
            {f"addr_0x{addr:03X}": Bin.values(addr) for addr in range(4096)},
            description="[CK-DECODE] 合法 CSR 有效写采样沿 n 观察到的 12 位编号，全 4096 编号逐值计数",
        ),
        CoverPointDef(
            "decode_target",
            {
                "pmp_cfg": Bin.values("pmp_cfg"),
                "pmp_addr": Bin.values("pmp_addr"),
                "pma_cfg": Bin.values("pma_cfg"),
                "pma_addr": Bin.values("pma_addr"),
                "pmp_cfg_odd_hole": Bin.values("pmp_cfg_odd_hole"),
                "pma_cfg_odd_hole": Bin.values("pma_cfg_odd_hole"),
                "outside": Bin.values("outside"),
            },
            description="[CK-DECODE] 采样沿 n 的固定译码目标（PMP/PMA 配置组、地址区含奇数、配置奇数空洞、区外）",
        ),
        CoverPointDef(
            "commit_outcome",
            {
                "table_updated": Bin.values("table_updated"),
                "table_held": Bin.values("table_held"),
            },
            description="[CK-DECODE] 提交沿 n+1 后两表相对前一状态的实测变化类别（命中更新或全表保持）",
        ),
    ),
    description="FG-API / FC-WRITE-DECODE：CSR 写采样与固定译码，观察 io_distributeCsr_w_bits_addr[11:0] 在采样沿的取值及提交沿两表导出字段的变化",
)

COV_WRITE_ALIGN_DEF = CoverGroupDef(
    "pmp_write_align",
    (
        CoverPointDef(
            "valid_transition",
            {
                "isolated_valid": Bin.values("isolated_valid"),
                "continuous_valid": Bin.values("continuous_valid"),
                "valid_then_invalid": Bin.values("valid_then_invalid"),
                "invalid_cycle": Bin.values("invalid_cycle"),
            },
            description="[CK-ALIGN] 连续拍 io_distributeCsr_w_valid 的历史转移（有效到无效、无效到有效、连续有效、无效拍）",
        ),
        CoverPointDef(
            "align_observation",
            {
                "sampled_history_commit": Bin.values("sampled_history_commit"),
                "current_bus_differs": Bin.values("current_bus_differs"),
                "same_target_new_data": Bin.values("same_target_new_data"),
                "invalid_isolates_prior_commit": Bin.values("invalid_isolates_prior_commit"),
                "idle_tail_no_residual": Bin.values("idle_tail_no_residual"),
            },
            description="[CK-ALIGN] 提交沿 n+1 两表变化与 n 沿采样历史、n+1 沿当前总线的对照观察及序列末空拍无残留",
        ),
    ),
    description="FG-API / FC-WRITE-ALIGN：一拍采样/提交对齐，观察相邻拍的 valid、CSR 编号与数据快照以及提交沿两表全字段快照",
)

COV_TABLE_CFG_DEF = CoverGroupDef(
    "pmp_table_cfg",
    (
        CoverPointDef(
            "table",
            {
                "pmp": Bin.values("pmp"),
                "pma": Bin.values("pma"),
            },
            description="[CK-CFG] 配置写命中的目标表（PMP 或 PMA）",
        ),
        CoverPointDef(
            "byte_pos",
            {f"j{j}": Bin.values(j) for j in range(8)},
            description="[CK-CFG] 组配置写的字节位置 j=0..7，对应项 8g+j",
        ),
        CoverPointDef(
            "input_mode",
            {f"a{m:02b}": Bin.values(m) for m in range(4)},
            description="[CK-CFG] 写入字节位 4:3 的四种输入模式 00/01/10/11",
        ),
        CoverPointDef(
            "wr_combo",
            {f"wr{w:02b}": Bin.values(w) for w in range(4)},
            description="[CK-CFG] 写入字节位 1:0 的四种 W/R 组合",
        ),
        CoverPointDef(
            "lock_history",
            {
                "unlocked_write": Bin.values("unlocked_write"),
                "locked_hold": Bin.values("locked_hold"),
                "partial_group_lock": Bin.values("partial_group_lock"),
                "self_lock_hold": Bin.values("self_lock_hold"),
                "post_lock_group_hold": Bin.values("post_lock_group_hold"),
                "post_lock_addr_reject": Bin.values("post_lock_addr_reject"),
            },
            description="[CK-CFG] 提交前逐字节锁历史（未锁写入、锁字节保持、部分锁定组、自锁后保持、PMA 隐藏锁后续组写保持与地址写拒绝）",
        ),
        CoverPointDef(
            "table_isolation",
            {
                "unselected_table_hold": Bin.values("unselected_table_hold"),
                "outside_group_hold": Bin.values("outside_group_hold"),
            },
            description="[CK-CFG] 配置写后未选表与组外项的保持观察",
        ),
    ),
    (
        CrossDef(
            "table_x_byte_pos",
            ("table", "byte_pos"),
            description="[CK-CFG] 两表与组内 8 个字节位置的交叉",
        ),
        CrossDef(
            "table_x_input_mode",
            ("table", "input_mode"),
            description="[CK-CFG] 两表与四种输入模式的交叉",
        ),
        CrossDef(
            "table_x_wr_combo",
            ("table", "wr_combo"),
            description="[CK-CFG] 两表与四种 W/R 组合的交叉",
        ),
        CrossDef(
            "table_x_lock_history",
            ("table", "lock_history"),
            description="[CK-CFG] 两表与逐字节锁及隐藏锁历史的交叉",
        ),
    ),
    description="FG-CORE / FC-CFG-WRITE：两表组配置写、逐字节锁与模式/WR 转换，观察提交沿后 io_pmp_i_cfg_l/a/x/w/r 与 io_pma_i_cfg_c/atomic/a/x/w/r（PMA 隐藏锁由后续写间接观察）",
)

COV_TABLE_ADDR_DEF = CoverGroupDef(
    "pmp_table_addr",
    (
        CoverPointDef(
            "table",
            {
                "pmp": Bin.values("pmp"),
                "pma": Bin.values("pma"),
            },
            description="[CK-ADDR] 地址写命中的目标表（PMP 或 PMA）",
        ),
        CoverPointDef(
            "permission",
            {
                "allowed": Bin.values("allowed"),
                "reject_self_lock": Bin.values("reject_self_lock"),
                "reject_next_lock_a01": Bin.values("reject_next_lock_a01"),
                "allow_next_lock_other": Bin.values("allow_next_lock_other"),
                "item31_self_only": Bin.values("item31_self_only"),
                "mode_a00_allowed": Bin.values("mode_a00_allowed"),
                "high18_nonzero": Bin.values("high18_nonzero"),
                "neighbor_cfg_allowed": Bin.values("neighbor_cfg_allowed"),
            },
            description="[CK-ADDR] 提交沿依据提交前表历史得到的地址写许可类别，含本项锁、邻项锁 A=01/非 01、末项、模式 00、高 18 位与邻项配置写",
        ),
        CoverPointDef(
            "item_boundary",
            {
                "item0": Bin.values("item0"),
                "cross_7_8": Bin.values("cross_7_8"),
                "cross_15_16": Bin.values("cross_15_16"),
                "cross_23_24": Bin.values("cross_23_24"),
                "item31": Bin.values("item31"),
            },
            description="[CK-ADDR] 地址写涉及的表项边界与跨组相邻项（0、7→8、15→16、23→24、31）",
        ),
    ),
    (
        CrossDef(
            "table_x_permission",
            ("table", "permission"),
            description="[CK-ADDR] 两表与地址写许可类别的交叉",
        ),
        CrossDef(
            "table_x_item_boundary",
            ("table", "item_boundary"),
            description="[CK-ADDR] 两表与表项边界/跨组位置的交叉",
        ),
    ),
    description="FG-CORE / FC-ADDR-WRITE：地址写许可与低 46 位裁剪，观察提交沿后 io_pmp_i_addr/mask/cfg_l 与 io_pma_i_addr/mask（PMA 锁由后续写间接观察）",
)

COV_TABLE_MASK_DEF = CoverGroupDef(
    "pmp_table_mask",
    (
        CoverPointDef(
            "table",
            {
                "pmp": Bin.values("pmp"),
                "pma": Bin.values("pma"),
            },
            description="[CK-MASK] 掩码重算或保持命中的目标表（PMP 或 PMA）",
        ),
        CoverPointDef(
            "trigger",
            {
                "addr_write_recalc": Bin.values("addr_write_recalc"),
                "cfg_write_recalc_high_a": Bin.values("cfg_write_recalc_high_a"),
                "cfg_no_trigger_low_a": Bin.values("cfg_no_trigger_low_a"),
                "rejected_addr_hold": Bin.values("rejected_addr_hold"),
                "locked_byte_hold": Bin.values("locked_byte_hold"),
            },
            description="[CK-MASK] 掩码更新的触发/保持类别（获准地址写、新高 A 位 4 为 1、新高 A 位 4 为 0、被拒写、锁字节保持）",
        ),
        CoverPointDef(
            "mask_shape",
            {
                "low12_ones": Bin.values("low12_ones"),
                "all_ones_48": Bin.values("all_ones_48"),
                "general_pattern": Bin.values("general_pattern"),
                "held_unchanged": Bin.values("held_unchanged"),
            },
            description="[CK-MASK] 提交沿后实测 mask[47:0] 的形态类别（最低 12 位全一、48 位全一、一般模式、保持）",
        ),
    ),
    (
        CrossDef(
            "table_x_trigger",
            ("table", "trigger"),
            description="[CK-MASK] 两表与掩码触发/保持类别的交叉",
        ),
        CrossDef(
            "table_x_mask_shape",
            ("table", "mask_shape"),
            description="[CK-MASK] 两表与掩码结果形态的交叉",
        ),
    ),
    description="FG-CORE / FC-MASK-RECALC：掩码公式与触发条件，观察提交沿同拍 io_pmp_i_addr/cfg_a/mask 与 io_pma_i_addr/cfg_a/mask 以及前后掩码变化",
)

COV_RESET_DEFAULT_DEF = CoverGroupDef(
    "pmp_reset_default",
    (
        CoverPointDef(
            "table",
            {
                "pmp": Bin.values("pmp"),
                "pma": Bin.values("pma"),
            },
            description="[CK-RESET] 复位稳定后完成全表比较的目标表（PMP 或 PMA）",
        ),
        CoverPointDef(
            "reset_context",
            {
                "first_power_on": Bin.values("first_power_on"),
                "after_write_deviation": Bin.values("after_write_deviation"),
                "async_off_edge": Bin.values("async_off_edge"),
                "valid_during_reset": Bin.values("valid_during_reset"),
            },
            description="[CK-RESET] 复位激励历史（首次上电后、写入偏离后、非时钟沿异步断言、复位期间有效写）",
        ),
        CoverPointDef(
            "default_field_group",
            {
                "pmp_all_zero": Bin.values("pmp_all_zero"),
                "pma_cfg_group0": Bin.values("pma_cfg_group0"),
                "pma_cfg_group1": Bin.values("pma_cfg_group1"),
                "pma_cfg_group2": Bin.values("pma_cfg_group2"),
                "pma_cfg_group3": Bin.values("pma_cfg_group3"),
                "pma_addr_0_19_zero": Bin.values("pma_addr_0_19_zero"),
                "pma_addr_20_31_init": Bin.values("pma_addr_20_31_init"),
                "pma_mask_0_30_fff": Bin.values("pma_mask_0_30_fff"),
                "pma_mask_31_allones": Bin.values("pma_mask_31_allones"),
            },
            description="[CK-RESET] 复位稳定后与硬编码默认表逐字段比较覆盖的字段组（PMP 全零、PMA 配置字组、地址初值、掩码初值）",
        ),
    ),
    (
        CrossDef(
            "table_x_reset_context",
            ("table", "reset_context"),
            description="[CK-RESET] 两表与复位激励上下文的交叉",
        ),
    ),
    description="FG-RECOVERY / FC-RESET-DEFAULT：高有效异步复位恢复默认表，观察 reset 断言稳定后两表全部导出字段",
)

COV_RESET_CANCEL_DEF = CoverGroupDef(
    "pmp_reset_cancel",
    (
        CoverPointDef(
            "history_at_assert",
            {
                "no_pending": Bin.values("no_pending"),
                "pending_write": Bin.values("pending_write"),
            },
            description="[CK-CANCEL] 复位断言时是否存在已采样未提交的待写历史",
        ),
        CoverPointDef(
            "release_first_cycle",
            {
                "idle": Bin.values("idle"),
                "valid_new_write": Bin.values("valid_new_write"),
            },
            description="[CK-CANCEL] 复位释放后首个上升沿是否送入新的有效写",
        ),
        CoverPointDef(
            "cancel_observation",
            {
                "pending_canceled": Bin.values("pending_canceled"),
                "valid_during_reset_no_select": Bin.values("valid_during_reset_no_select"),
                "idle_reset_no_side_effect": Bin.values("idle_reset_no_side_effect"),
                "release_idle_no_change": Bin.values("release_idle_no_change"),
                "release_new_commit_once": Bin.values("release_new_commit_once"),
            },
            description="[CK-CANCEL] 复位取消与释放行为观察（待写被取消、复位中有效数据无选择、空闲复位无副作用、释放空闲不改表、释放首拍新写次沿提交一次）",
        ),
    ),
    (
        CrossDef(
            "history_x_release_first_cycle",
            ("history_at_assert", "release_first_cycle"),
            description="[CK-CANCEL] 复位断言时历史与释放首拍有效性的交叉",
        ),
    ),
    description="FG-RECOVERY / FC-RESET-CANCEL：复位优先取消在途写与释放时序，观察复位稳定后及释放后两沿的两表全表导出字段",
)

COVERAGE_DEFINITIONS = {
    "pmp.write.decode": COV_WRITE_DECODE_DEF,
    "pmp.write.align": COV_WRITE_ALIGN_DEF,
    "pmp.table.cfg": COV_TABLE_CFG_DEF,
    "pmp.table.addr": COV_TABLE_ADDR_DEF,
    "pmp.table.mask": COV_TABLE_MASK_DEF,
    "pmp.reset.default": COV_RESET_DEFAULT_DEF,
    "pmp.reset.cancel": COV_RESET_CANCEL_DEF,
}


class PMPCoverage:
    """Transaction-level sampling interface for PMP functional coverage.

    The monitor/reference-model consumption path classifies each real DUT
    transaction on its observation edge and calls the matching ``sample_*``
    method. Every method forwards the classified transaction attributes to
    ``CoverGroup.sample()`` on the group instantiated from its definition, so
    the same group instance that declares the points/crosses is the sampling
    entry. Actual signal wiring and bin hits are verified in the environment
    and test stages.
    """

    def __init__(self, run_id=None, run_metadata=None):
        self.write_decode = COV_WRITE_DECODE_DEF.instantiate(
            "pmp.write.decode",
            run_id=run_id,
            run_metadata=run_metadata,
        )
        self.write_align = COV_WRITE_ALIGN_DEF.instantiate(
            "pmp.write.align",
            run_id=run_id,
            run_metadata=run_metadata,
        )
        self.table_cfg = COV_TABLE_CFG_DEF.instantiate(
            "pmp.table.cfg",
            run_id=run_id,
            run_metadata=run_metadata,
        )
        self.table_addr = COV_TABLE_ADDR_DEF.instantiate(
            "pmp.table.addr",
            run_id=run_id,
            run_metadata=run_metadata,
        )
        self.table_mask = COV_TABLE_MASK_DEF.instantiate(
            "pmp.table.mask",
            run_id=run_id,
            run_metadata=run_metadata,
        )
        self.reset_default = COV_RESET_DEFAULT_DEF.instantiate(
            "pmp.reset.default",
            run_id=run_id,
            run_metadata=run_metadata,
        )
        self.reset_cancel = COV_RESET_CANCEL_DEF.instantiate(
            "pmp.reset.cancel",
            run_id=run_id,
            run_metadata=run_metadata,
        )

    def as_dict(self):
        return {
            "pmp.write.decode": self.write_decode,
            "pmp.write.align": self.write_align,
            "pmp.table.cfg": self.table_cfg,
            "pmp.table.addr": self.table_addr,
            "pmp.table.mask": self.table_mask,
            "pmp.reset.default": self.reset_default,
            "pmp.reset.cancel": self.reset_cancel,
        }

    def sample_write_decode(self, *, csr_addr, decode_target, commit_outcome):
        return self.write_decode.sample(
            {
                "csr_addr": csr_addr,
                "decode_target": decode_target,
                "commit_outcome": commit_outcome,
            }
        )

    def sample_write_align(self, *, valid_transition, align_observation):
        return self.write_align.sample(
            {
                "valid_transition": valid_transition,
                "align_observation": align_observation,
            }
        )

    def sample_table_cfg(
        self,
        *,
        table,
        byte_pos,
        input_mode,
        wr_combo,
        lock_history,
        table_isolation,
    ):
        return self.table_cfg.sample(
            {
                "table": table,
                "byte_pos": byte_pos,
                "input_mode": input_mode,
                "wr_combo": wr_combo,
                "lock_history": lock_history,
                "table_isolation": table_isolation,
            }
        )

    def sample_table_addr(self, *, table, permission, item_boundary):
        return self.table_addr.sample(
            {
                "table": table,
                "permission": permission,
                "item_boundary": item_boundary,
            }
        )

    def sample_table_mask(self, *, table, trigger, mask_shape):
        return self.table_mask.sample(
            {
                "table": table,
                "trigger": trigger,
                "mask_shape": mask_shape,
            }
        )

    def sample_reset_default(self, *, table, reset_context, default_field_group):
        return self.reset_default.sample(
            {
                "table": table,
                "reset_context": reset_context,
                "default_field_group": default_field_group,
            }
        )

    def sample_reset_cancel(
        self,
        *,
        history_at_assert,
        release_first_cycle,
        cancel_observation,
    ):
        return self.reset_cancel.sample(
            {
                "history_at_assert": history_at_assert,
                "release_first_cycle": release_first_cycle,
                "cancel_observation": cancel_observation,
            }
        )


def create_groups(run_id=None, run_metadata=None):
    return PMPCoverage(run_id=run_id, run_metadata=run_metadata).as_dict()
