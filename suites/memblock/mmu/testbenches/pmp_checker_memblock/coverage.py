"""Functional coverage model for PMPChecker_9.

The four formal groups mirror the component specification Coverage Summary
(COV-SAMPLE, COV-CMD, COV-EDGE, COV-RESET). Sampling is performed by the
transaction consumer after it captures the real DUT outputs and computes the
independent model classification; the consumer calls the matching sample
method on ``PMPCheckerCoverage`` exactly once per observed cycle or event.
"""

from __future__ import annotations

from toffee import Bin, CoverGroupDef, CoverPointDef, CrossDef


COV_SAMPLE = CoverGroupDef(
    "COV-SAMPLE",
    (
        CoverPointDef(
            "valid",
            {"accepted": Bin.values(1), "idle": Bin.values(0)},
            description="[CK-INPUT] 实际激励计数：复位低时每个上升沿观察 io_req_valid，1 表示新查询被接受并采样，0 表示空拍保持上一快照",
        ),
        CoverPointDef(
            "history",
            {
                "consecutive": Bin.values("consecutive"),
                "after_idle": Bin.values("after_idle"),
                "idle_hold": Bin.values("idle_hold"),
            },
            description="[CK-HOLD] 实际激励计数：按接受历史分类当前拍，连续两笔有效为 consecutive，空拍后有效为 after_idle，空拍保持为 idle_hold",
        ),
        CoverPointDef(
            "policy_changed",
            {"same": Bin.values(0), "changed": Bin.values(1)},
            description="[CK-HOLD] 实际激励计数：本拍相对上一拍的地址、命令、模式、调试或两表策略是否变化；空拍变化不得改写已采结果",
        ),
    ),
    (
        CrossDef(
            "valid_x_policy",
            ("valid", "policy_changed"),
            description="[CK-HOLD] 实际激励交叉：有效/空拍 × 载荷策略保持/翻转，空拍翻转必须保持旧结果",
        ),
    ),
    goal=100.0,
    description="COV-SAMPLE：接受沿与空拍、连续/间隔、策略翻转与有效性交叉；复位拍不采样；正确性由同轮对应检查点的独立模型 ut_check 比较判定。",
)

COV_CMD = CoverGroupDef(
    "COV-CMD",
    (
        CoverPointDef(
            "cmd",
            {
                "cmd_0": Bin.values(0),
                "cmd_1": Bin.values(1),
                "cmd_2": Bin.values(2),
                "cmd_3": Bin.values(3),
                "cmd_4": Bin.values(4),
                "cmd_5": Bin.values(5),
                "cmd_6": Bin.values(6),
                "cmd_7": Bin.values(7),
            },
            description="[CK-DECODE] 实际激励计数：已接受快照的 io_req_bits_cmd 编码 0..7，每个编码至少一次",
        ),
        CoverPointDef(
            "table_hits",
            {
                "both": Bin.values("both"),
                "pmp_only": Bin.values("pmp_only"),
                "pma_only": Bin.values("pma_only"),
                "none": Bin.values("none"),
            },
            description="[CK-DECODE] 独立预期计数：两表对同一地址的命中组合，双中/仅PMP/仅PMA/全失配",
        ),
        CoverPointDef(
            "resp_mmio",
            {"mmio_0": Bin.values(0), "mmio_1": Bin.values(1)},
            description="[CK-DECODE] DUT 实测计数：沿后稳定窗口的 io_resp_mmio，1 表示 MMIO 分类",
        ),
        CoverPointDef(
            "pma_atomic",
            {"atomic_0": Bin.values(0), "atomic_1": Bin.values(1)},
            description="[CK-DECODE] 独立预期计数：选中 PMA 项的 Atomic 属性 T，覆盖命令 4/5 对 T 的额外依赖",
        ),
        CoverPointDef(
            "pmp_hit",
            {"hit": Bin.values(1), "default_slot": Bin.values(0)},
            description="[CK-PROMOTE] 独立预期计数：PMP 是否命中；未命中时走默认槽，三权取 mode[1]",
        ),
        CoverPointDef(
            "pmp_lock",
            {"unlocked": Bin.values(0), "locked": Bin.values(1)},
            description="[CK-PROMOTE] 独立预期计数：选中 PMP 项的 cfg_l；无命中默认槽按未锁定计数",
        ),
        CoverPointDef(
            "mode_high",
            {"mode1_0": Bin.values(0), "mode1_1": Bin.values(1)},
            description="[CK-PROMOTE] 实际激励计数：采样沿 io_check_env_mode[1]，决定未锁定项提权与默认槽三权",
        ),
        CoverPointDef(
            "mode_low",
            {"mode0_0": Bin.values(0), "mode0_1": Bin.values(1)},
            description="[CK-PROMOTE] 实际激励计数：采样沿 io_check_env_mode[0] 的两个取值，用于 mode[0] 差分",
        ),
    ),
    (
        CrossDef(
            "cmd_x_atomic",
            ("cmd", "pma_atomic"),
            description="[CK-DECODE] 实际激励交叉：命令 0..7 × PMA Atomic T，覆盖命令 4/5 的 T 依赖",
        ),
        CrossDef(
            "mode1_x_lock",
            ("mode_high", "pmp_lock"),
            description="[CK-PROMOTE] 实际激励交叉：mode[1] × cfg_l，覆盖提权、锁定保留与 mode[1]=0 保留",
        ),
    ),
    goal=100.0,
    description="COV-CMD：命令 0..7、两表命中组合、MMIO、Atomic、模式高位与锁定交叉；正确性由同轮对应检查点的独立模型 ut_check 比较判定。",
)

COV_EDGE = CoverGroupDef(
    "COV-EDGE",
    (
        CoverPointDef(
            "window_point",
            {
                "p_3801ffff": Bin.values(0x3801FFFF),
                "p_38020000": Bin.values(0x38020000),
                "p_38020fff": Bin.values(0x38020FFF),
                "p_38021000": Bin.values(0x38021000),
            },
            description="[CK-MATCH] 实际激励计数：调试窗口相邻四点请求地址 0x3801FFFF/0x38020000/0x38020FFF/0x38021000",
        ),
        CoverPointDef(
            "debug",
            {"debug_0": Bin.values(0), "debug_1": Bin.values(1)},
            description="[CK-MATCH] 实际激励计数：采样沿 io_check_env_debug 的 0/1 取值",
        ),
        CoverPointDef(
            "match_mode",
            {
                "mode_0": Bin.values(0),
                "mode_1": Bin.values(1),
                "mode_2": Bin.values(2),
                "mode_3": Bin.values(3),
            },
            description="[CK-MATCH] 实际激励计数：本次受验表项 cfg_a 方式 0..3（0关闭/1范围/2-3掩码）",
        ),
        CoverPointDef(
            "range_case",
            {
                "i0_below": Bin.values("i0_below"),
                "lower_endpoint": Bin.values("lower_endpoint"),
                "upper_endpoint": Bin.values("upper_endpoint"),
                "interior": Bin.values("interior"),
                "empty_interval": Bin.values("empty_interval"),
                "disabled_lower": Bin.values("disabled_lower"),
            },
            description="[CK-MATCH] 实际激励计数：范围方式边界——i=0 下界、前项下界端点、上界端点、区间内、空区间、前项关闭仍贡献下界；非范围方式传 not_applicable 不计",
        ),
        CoverPointDef(
            "mask_case",
            {
                "mask_zero": Bin.values("mask_zero"),
                "mask_all_ones": Bin.values("mask_all_ones"),
                "mask_partial": Bin.values("mask_partial"),
            },
            description="[CK-MATCH] 实际激励计数：掩码方式边界——mask 全0、全1、部分位为1；非掩码方式传 not_applicable 不计",
        ),
        CoverPointDef(
            "cfg_align",
            {
                "low10_zero": Bin.values("low10_zero"),
                "low10_nonzero": Bin.values("low10_nonzero"),
            },
            description="[CK-MATCH] 实际激励计数：46位配置地址端口低10位为0或非0，用于核对边界补零对齐",
        ),
        CoverPointDef(
            "priority_case",
            {
                "idx0_31_overlap": Bin.values("idx0_31_overlap"),
                "pmp_pma_diff_index": Bin.values("pmp_pma_diff_index"),
                "locked_item_hit": Bin.values("locked_item_hit"),
            },
            description="[CK-MATCH] 独立预期计数：索引0与31重叠、两表选中不同索引、锁定项仍命中；其他查询传 none 不计",
        ),
    ),
    (
        CrossDef(
            "window_x_debug",
            ("window_point", "debug"),
            description="[CK-MATCH] 实际激励交叉：窗口四点 × 调试许可 0/1，共八次接受；debug=0 时窗口内强制失配",
        ),
    ),
    goal=100.0,
    description="COV-EDGE：调试窗口四点×debug、范围两端、掩码边界、方式0..3、索引0/31重叠与对齐；正确性由同轮对应检查点的独立模型 ut_check 比较判定。",
)

COV_RESET = CoverGroupDef(
    "COV-RESET",
    (
        CoverPointDef(
            "reset_event",
            {
                "between_edges": Bin.values("between_edges"),
                "same_edge": Bin.values("same_edge"),
                "during_reset": Bin.values("during_reset"),
                "release_idle": Bin.values("release_idle"),
                "immediate_recovery": Bin.values("immediate_recovery"),
                "delayed_recovery": Bin.values("delayed_recovery"),
            },
            description="[CK-CLEAR] 实际激励计数：沿间异步清除、同沿 valid=1、复位期间拍、释放后空拍、释放后立即首笔、延迟恢复首笔",
        ),
        CoverPointDef(
            "reset",
            {"reset_0": Bin.values(0), "reset_1": Bin.values(1)},
            description="[CK-CLEAR] 实际激励计数：事件拍 reset 电平",
        ),
        CoverPointDef(
            "valid",
            {"idle": Bin.values(0), "accepted": Bin.values(1)},
            description="[CK-CLEAR] 实际激励计数：事件拍 io_req_valid 电平",
        ),
    ),
    (
        CrossDef(
            "reset_x_valid",
            ("reset", "valid"),
            description="[CK-CLEAR] 实际激励交叉：复位与有效交叉，覆盖复位同沿有效写入与释放后空拍/首笔",
        ),
    ),
    goal=100.0,
    description="COV-RESET：沿间/同沿清除、复位期间有效写入、释放后空拍与首笔恢复；正确性由同轮对应检查点的独立模型 ut_check 比较判定。",
)

FORMAL_GROUPS = {
    "COV-SAMPLE": COV_SAMPLE,
    "COV-CMD": COV_CMD,
    "COV-EDGE": COV_EDGE,
    "COV-RESET": COV_RESET,
}

PLANNED_CHECKPOINTS = (
    "CK-INPUT",
    "CK-HOLD",
    "CK-MATCH",
    "CK-PROMOTE",
    "CK-DECODE",
    "CK-CLEAR",
)

COVERAGE_CHECKPOINT_MAP = {
    "COV-SAMPLE": ("CK-INPUT", "CK-HOLD"),
    "COV-CMD": ("CK-DECODE", "CK-PROMOTE"),
    "COV-EDGE": ("CK-MATCH",),
    "COV-RESET": ("CK-CLEAR",),
}


class PMPCheckerCoverage:
    """Own one instance of each formal coverage group and expose sample entries."""

    def __init__(self) -> None:
        self.sample = COV_SAMPLE.instantiate("pmpchecker_9.COV-SAMPLE")
        self.cmd = COV_CMD.instantiate("pmpchecker_9.COV-CMD")
        self.edge = COV_EDGE.instantiate("pmpchecker_9.COV-EDGE")
        self.reset = COV_RESET.instantiate("pmpchecker_9.COV-RESET")

    def sample_cycle(self, *, valid: int, history: str, policy_changed: int) -> None:
        """Sample one reset-low clock cycle for COV-SAMPLE; the caller skips reset cycles."""
        self.sample.sample(
            {
                "valid": valid,
                "history": history,
                "policy_changed": policy_changed,
            }
        )

    def sample_accepted(
        self,
        *,
        cmd: int,
        table_hits: str,
        resp_mmio: int,
        pma_atomic: int,
        pmp_hit: int,
        pmp_lock: int,
        mode_high: int,
        mode_low: int,
    ) -> None:
        """Sample one accepted transaction after its post-edge outputs are captured."""
        self.cmd.sample(
            {
                "cmd": cmd,
                "table_hits": table_hits,
                "resp_mmio": resp_mmio,
                "pma_atomic": pma_atomic,
                "pmp_hit": pmp_hit,
                "pmp_lock": pmp_lock,
                "mode_high": mode_high,
                "mode_low": mode_low,
            }
        )

    def sample_edge(
        self,
        *,
        window_point: int,
        debug: int,
        match_mode: int,
        range_case: str,
        mask_case: str,
        cfg_align: str,
        priority_case: str,
    ) -> None:
        """Sample one accepted boundary transaction for COV-EDGE."""
        self.edge.sample(
            {
                "window_point": window_point,
                "debug": debug,
                "match_mode": match_mode,
                "range_case": range_case,
                "mask_case": mask_case,
                "cfg_align": cfg_align,
                "priority_case": priority_case,
            }
        )

    def sample_reset(self, *, reset: int, valid: int, reset_event: str) -> None:
        """Sample one reset or recovery event for COV-RESET."""
        self.reset.sample(
            {
                "reset": reset,
                "valid": valid,
                "reset_event": reset_event,
            }
        )


def validate_coverage_contract() -> None:
    """Self-check the coverage-to-checkpoint traceability metadata."""
    covered = [ck for cks in COVERAGE_CHECKPOINT_MAP.values() for ck in cks]
    if set(covered) != set(PLANNED_CHECKPOINTS):
        raise AssertionError(
            f"coverage checkpoint mapping mismatch: {sorted(set(covered))} != {sorted(PLANNED_CHECKPOINTS)}"
        )
    if len(covered) != len(set(covered)):
        raise AssertionError("checkpoint assigned to more than one coverage group")
    for cov_id in FORMAL_GROUPS:
        if cov_id not in COVERAGE_CHECKPOINT_MAP:
            raise AssertionError(f"coverage group {cov_id} has no checkpoint mapping")
    for cov_id in COVERAGE_CHECKPOINT_MAP:
        if cov_id not in FORMAL_GROUPS:
            raise AssertionError(f"checkpoint mapping references undefined coverage group {cov_id}")
