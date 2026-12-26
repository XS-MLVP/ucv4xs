"""Functional coverage model for the SbufferData unit-test project.

The model is organised by the design specification behavior groups
("FG-WRITE", "FG-FLUSH", "FG-RESET", "FG-TIMING") and their
checkpoints.  Every formal coverpoint/cross description starts with the
checkpoint IDs it covers, for example [CK-BYTE-MASK-WRITE], so the
specification traceability can be checked mechanically.

Sampling is transaction level and only records compared transactions.  The
environment's consumer path compares the observed DUT snapshot with the
independent input-history model first and then calls the matching
SbufferDataCoverage.sample_* method with the comparison results.  The
formal groups use the default capture=True so a full run reports them in
the functional coverage JSON.  The auxiliary classification self-check group
is instantiated with capture=False and checked locally through
report().

Observed ports / transaction attributes:
- io_writeReq_0/1_*: valid, bits_wvec, bits_mask, bits_data,
  bits_vwordOffset, bits_wline
- io_maskFlushReq_0_*: valid, bits_wvec
- reset
- io_dataOut_* and io_maskOut_* snapshots at the capture edge and the
  commit edge (and on idle cycles)
"""

from __future__ import annotations

from typing import Any, Mapping

from toffee import Bin, CoverGroupDef, CoverPointDef, CrossDef, Iff


FULL_MASK = 0xFFFF
ROW_COUNT = 16
LANE_COUNT = 4
BYTE_COUNT = 16


def classify_mask(mask: int) -> str:
    """Classify a 16-bit byte mask for coverage bins."""
    value = int(mask) & FULL_MASK
    if value == 0:
        return "zero"
    if value == FULL_MASK:
        return "all"
    if value & (value - 1) == 0:
        return "single"
    return "multi"


def classify_wvec(wvec: int) -> str:
    """Classify a 16-bit line bitmap by the number of selected lines."""
    value = int(wvec) & FULL_MASK
    if value == 0:
        return "none"
    count = value.bit_count()
    if count == 1:
        return "single"
    if count == 2:
        return "two"
    if count < ROW_COUNT:
        return "many"
    return "all"


def lane_of(vword_offset: int) -> int:
    """Return the selected lane: only vwordOffset[1:0] participates."""
    return int(vword_offset) & 0x3


def payload_kind(data: int) -> str:
    """Classify a 128-bit write payload as zero or nonzero."""
    return "zero" if (int(data) & ((1 << 128) - 1)) == 0 else "nonzero"


def classify_dual_port(
    port0: Mapping[str, Any], port1: Mapping[str, Any]
) -> str:
    """Classify two same-cycle write requests for the dual-port matrix."""
    w0 = int(port0.get("wvec", 0)) & FULL_MASK
    w1 = int(port1.get("wvec", 0)) & FULL_MASK
    m0 = FULL_MASK if port0.get("wline", 0) else int(port0.get("mask", 0)) & FULL_MASK
    m1 = FULL_MASK if port1.get("wline", 0) else int(port1.get("mask", 0)) & FULL_MASK
    l0 = lane_of(int(port0.get("vword_offset", 0)))
    l1 = lane_of(int(port1.get("vword_offset", 0)))
    if (w0 & w1) == 0:
        return "diff_line"
    if l0 != l1:
        return "diff_lane"
    if (m0 & m1) == 0:
        return "same_lane_disjoint"
    return "same_byte_overlap"


def classify_accum(
    prior_row_mask: int, prior_lane_mask: int, new_mask: int
) -> str:
    """Classify a continued byte write into a row already holding mask bits."""
    row = int(prior_row_mask) & FULL_MASK
    lane = int(prior_lane_mask) & FULL_MASK
    mask = int(new_mask) & FULL_MASK
    if row == 0:
        return "first"
    if lane == 0:
        return "cross_lane_accum"
    if mask & lane:
        return "same_lane_overwrite"
    return "subset_mask_accum"


def classify_concurrent(
    flush_wvec: int,
    write_wvec: int,
    write_wline: int,
    write_mask: int,
) -> str:
    """Classify a same-cycle maskFlushReq + writeReq pair."""
    fvec = int(flush_wvec) & FULL_MASK
    wvec = int(write_wvec) & FULL_MASK
    if (fvec & wvec) == 0:
        return "different_line"
    if write_wline:
        return "same_line_wline"
    return "same_line_partial_mask"


def _iff(field: str) -> Iff:
    return Iff.equals(field, 1)


# ---------------------------------------------------------------------------
# Formal functional coverage groups (capture=True when instantiated by env)
# ---------------------------------------------------------------------------

# Toffee 2.5 separates coverpoints and crosses in CoverGroupDef; keep the
# checkpoint declarations in one source tuple and split them at definition time.
def _cover_group(name, items, *, description=""):
    points = tuple(item for item in items if isinstance(item, CoverPointDef))
    crosses = tuple(item for item in items if isinstance(item, CrossDef))
    return CoverGroupDef(name, points, crosses, description=description)


WRITE_COVERAGE = _cover_group(
    "FG-WRITE",
    (
        CoverPointDef(
            "mask_kind",
            {
                "zero": Bin.values("zero"),
                "single": Bin.values("single"),
                "multi": Bin.values("multi"),
                "all": Bin.values("all"),
            },
            iff=_iff("is_byte_write"),
            description=(
                "[CK-BYTE-MASK-WRITE] M-BYTE-SINGLE/M-BYTE-MULTI/M-BYTE-ALL/"
                "M-BYTE-ZERO 有效字节写（wline=0）的 mask 分桶：全 0、单字节、"
                "多字节子集、全 1；观察 writeReq.bits_mask 并仅在比较通过后采样"
            ),
        ),
        CoverPointDef(
            "byte_unselected_held",
            {"held": Bin.values(1)},
            iff=_iff("is_byte_write"),
            description=(
                "[CK-BYTE-MASK-WRITE] M-BYTE-UNSELECTED 提交沿后未选行、未选 lane "
                "与未命中字节保持；比较器确认后采样"
            ),
        ),
        CrossDef(
            "byte_mask_outcome",
            ("mask_kind", "byte_unselected_held"),
            iff=_iff("is_byte_write"),
            description=(
                "[CK-BYTE-MASK-WRITE] M-BYTE-SINGLE/M-BYTE-MULTI/M-BYTE-ALL/"
                "M-BYTE-UNSELECTED 四类 mask 写入均完成预期更新且未选位置保持"
            ),
        ),
        CoverPointDef(
            "wline_kind",
            {
                "byte_mask": Bin.values("byte_mask"),
                "line_zero_payload": Bin.values("line_zero_payload"),
            },
            iff=_iff("is_valid_write"),
            description=(
                "[CK-WLINE-BROADCAST] M-WLINE-ZERO 有效写请求的 wline=0 字节掩码写"
                "与 wline=1 零 payload 整行广播；观察 writeReq.bits_wline 与 bits_data"
            ),
        ),
        CoverPointDef(
            "wline_mask_kind",
            {
                "zero": Bin.values("zero"),
                "nonzero": Bin.values("nonzero"),
            },
            iff=_iff("is_wline_zero_write"),
            description=(
                "[CK-WLINE-BROADCAST] M-WLINE-IGNORE-MASK wline=1 时 mask=0 与非零"
                "部分掩码均被忽略并广播整行"
            ),
        ),
        CoverPointDef(
            "wline_other_rows_held",
            {"held": Bin.values(1)},
            iff=_iff("is_wline_zero_write"),
            description=(
                "[CK-WLINE-BROADCAST] M-WLINE-OTHER-ROWS wline 广播时未置位行 "
                "data/mask 保持"
            ),
        ),
        CoverPointDef(
            "wline_nonzero_diag",
            {"broadcast_nonzero": Bin.values(1)},
            iff=_iff("is_wline_nonzero_write"),
            weight=0,
            description=(
                "[CK-WLINE-BROADCAST] M-WLINE-NONZERO 诊断项：wline=1 非零 payload "
                "广播；合同未确认，权重 0 不计入目标"
            ),
        ),
        CoverPointDef(
            "lane",
            {
                "lane0": Bin.values(0),
                "lane1": Bin.values(1),
                "lane2": Bin.values(2),
                "lane3": Bin.values(3),
            },
            iff=_iff("is_byte_write"),
            description=(
                "[CK-LANE-SELECT] M-LANE-EACH vwordOffset[1:0] 选择 lane 0..3；"
                "观察写请求低位与目标 lane 输出"
            ),
        ),
        CoverPointDef(
            "lane_unselected_held",
            {"held": Bin.values(1)},
            iff=_iff("is_byte_write"),
            description=(
                "[CK-LANE-SELECT] M-LANE-EACH 未被 vwordOffset[1:0] 选中的其余 "
                "3 个 lane 保持"
            ),
        ),
        CoverPointDef(
            "lane_high_alias_diag",
            {"same_lane": Bin.values(1)},
            iff=_iff("is_lane_high_alias"),
            weight=0,
            description=(
                "[CK-LANE-SELECT] M-LANE-HIGH-ALIAS 诊断项：vwordOffset[43:2] 非零"
                "高位不改变 lane 选择；合同未确认，权重 0"
            ),
        ),
        CoverPointDef(
            "wvec_kind",
            {
                "single": Bin.values("single"),
                "two": Bin.values("two"),
                "many": Bin.values("many"),
                "all": Bin.values("all"),
            },
            iff=_iff("is_valid_write"),
            description=(
                "[CK-WVEC-MULTILINE] M-WVEC-TWO/M-WVEC-MANY wvec 行位图分桶："
                "单行、两行、多行（3..15）、全 16 行；观察 writeReq.bits_wvec "
                "与所有置位行输出"
            ),
        ),
        CoverPointDef(
            "wvec_unselected_held",
            {"held": Bin.values(1)},
            iff=_iff("is_valid_write"),
            description=(
                "[CK-WVEC-MULTILINE] M-WVEC-TWO/M-WVEC-MANY 未置位行 data/mask 保持"
            ),
        ),
        CoverPointDef(
            "invalid_write_kind",
            {
                "wline_zero": Bin.values("wline_zero"),
                "wline_one": Bin.values("wline_one"),
            },
            iff=_iff("is_invalid_write"),
            description=(
                "[CK-INVALID-WRITE] M-INVALID-WRITE/M-INVALID-WRITE-WLINE "
                "writeReq.valid=0 且 payload 任意，覆盖 wline=0 与 wline=1"
            ),
        ),
        CoverPointDef(
            "invalid_no_side_effect",
            {"no_update": Bin.values(1)},
            iff=_iff("is_invalid_write"),
            description=(
                "[CK-INVALID-WRITE] M-INVALID-WRITE/M-INVALID-WRITE-WLINE 无效写"
                "请求拍及后续空闲拍 dataOut/maskOut 无任何更新"
            ),
        ),
        CoverPointDef(
            "dual_port_kind",
            {
                "diff_line": Bin.values("diff_line"),
                "diff_lane": Bin.values("diff_lane"),
                "same_lane_disjoint": Bin.values("same_lane_disjoint"),
            },
            iff=_iff("is_dual_port_write"),
            description=(
                "[CK-DUAL-PORT] M-DUAL-DIFFLINE/M-DUAL-DIFFLANE/M-DUAL-DISJOINT "
                "双端口同拍有效：异行、同行异 lane、同 lane 不重叠字节合并"
            ),
        ),
        CoverPointDef(
            "dual_merge_ok",
            {"merged": Bin.values(1)},
            iff=_iff("is_dual_port_write"),
            description=(
                "[CK-DUAL-PORT] M-DUAL-DIFFLINE/M-DUAL-DIFFLANE/M-DUAL-DISJOINT "
                "双端口非重叠写入均生效且互不破坏"
            ),
        ),
        CoverPointDef(
            "dual_overlap_diag",
            {"overlap_priority": Bin.values(1)},
            iff=_iff("is_dual_overlap"),
            weight=0,
            description=(
                "[CK-DUAL-PORT] M-DUAL-OVERLAP 诊断项：双端口同字节重叠优先级；"
                "合同未确认，权重 0"
            ),
        ),
        CrossDef(
            "dual_port_outcome",
            ("dual_port_kind", "dual_merge_ok"),
            iff=_iff("is_dual_port_write"),
            description=(
                "[CK-DUAL-PORT] M-DUAL-DIFFLINE/M-DUAL-DIFFLANE/M-DUAL-DISJOINT "
                "三类非重叠双端口组合均完成合并比较"
            ),
        ),
        CoverPointDef(
            "accum_kind",
            {
                "cross_lane_accum": Bin.values("cross_lane_accum"),
                "subset_mask_accum": Bin.values("subset_mask_accum"),
                "same_lane_overwrite": Bin.values("same_lane_overwrite"),
            },
            iff=_iff("is_accum_continuation"),
            description=(
                "[CK-WRITE-ACCUM] M-ACCUM-MASK/M-ACCUM-OVERWRITE 同一行连续写："
                "跨 lane 累积、同 lane 子集 mask 累积、同 lane 已写字节覆盖"
            ),
        ),
        CoverPointDef(
            "accum_preserved",
            {"preserved": Bin.values(1)},
            iff=_iff("is_accum_continuation"),
            description=(
                "[CK-WRITE-ACCUM] M-ACCUM-MASK/M-ACCUM-OVERWRITE 后写只更新命中"
                "字节，未命中字节 data/mask 保持"
            ),
        ),
        CrossDef(
            "accum_outcome",
            ("accum_kind", "accum_preserved"),
            iff=_iff("is_accum_continuation"),
            description=(
                "[CK-WRITE-ACCUM] M-ACCUM-MASK/M-ACCUM-OVERWRITE 三类连续写均保留"
                "未命中字节"
            ),
        ),
    ),
    description=(
        "对应 FG-WRITE（FC-BYTE-MASK-WRITE、FC-WLINE-BROADCAST、FC-LANE-SELECT、"
        "FC-WVEC-MULTILINE、FC-INVALID-WRITE、FC-DUAL-PORT、FC-WRITE-ACCUM）；"
        "观察 writeReq_0/1 的 valid、wvec、mask、data、vwordOffset、wline "
        "与提交后 dataOut/maskOut 快照"
    ),
)


FLUSH_COVERAGE = _cover_group(
    "FG-FLUSH",
    (
        CoverPointDef(
            "flush_wvec_kind",
            {
                "single": Bin.values("single"),
                "two": Bin.values("two"),
                "many": Bin.values("many"),
                "all": Bin.values("all"),
            },
            iff=_iff("is_standalone_flush"),
            description=(
                "[CK-FLUSH-WVEC] M-FLUSH-WVEC-MULTI maskFlushReq.wvec 行位图分桶："
                "单行、两行、多行、全 16 行；观察 maskFlushReq.bits_wvec "
                "与所有置位行 maskOut"
            ),
        ),
        CoverPointDef(
            "flush_wvec_unset_preserved",
            {"preserved": Bin.values(1)},
            iff=_iff("is_standalone_flush"),
            description=(
                "[CK-FLUSH-WVEC] M-FLUSH-WVEC-UNSET 多位图清理时未置位行 "
                "mask/data 保持"
            ),
        ),
        CoverPointDef(
            "flush_line_cleared",
            {"cleared": Bin.values(1)},
            iff=_iff("is_single_line_flush"),
            description=(
                "[CK-FLUSH-LINE] M-FLUSH-LINE-CLEAR 单行清理提交沿后目标行 "
                "64 个 maskOut 位清 0"
            ),
        ),
        CoverPointDef(
            "flush_line_data_preserved",
            {"preserved": Bin.values(1)},
            iff=_iff("is_single_line_flush"),
            description=(
                "[CK-FLUSH-LINE] M-FLUSH-LINE-CLEAR 单行清理后已知 dataOut "
                "字节保持写入值"
            ),
        ),
        CoverPointDef(
            "flush_line_other_preserved",
            {"preserved": Bin.values(1)},
            iff=_iff("is_single_line_flush"),
            description=(
                "[CK-FLUSH-LINE] M-FLUSH-LINE-OTHER 清理未置位行的 mask 与 data 不变"
            ),
        ),
        CoverPointDef(
            "concurrent_kind",
            {
                "same_line_partial_mask": Bin.values("same_line_partial_mask"),
                "same_line_wline": Bin.values("same_line_wline"),
                "different_line": Bin.values("different_line"),
            },
            iff=_iff("is_concurrent_flush_write"),
            description=(
                "[CK-FLUSH-WRITE-CONCURRENT] M-FLUSH-WRITE-SAME-MASK/"
                "M-FLUSH-WRITE-SAME-WLINE/M-FLUSH-WRITE-DIFF 同拍清理与写组合分类"
            ),
        ),
        CoverPointDef(
            "concurrent_result_ok",
            {"ok": Bin.values(1)},
            iff=_iff("is_concurrent_flush_write"),
            description=(
                "[CK-FLUSH-WRITE-CONCURRENT] M-FLUSH-WRITE-SAME-MASK/"
                "M-FLUSH-WRITE-SAME-WLINE/M-FLUSH-WRITE-DIFF 先清后写、data 保留"
                "并更新命中字节、异行互不影响"
            ),
        ),
        CrossDef(
            "concurrent_outcome",
            ("concurrent_kind", "concurrent_result_ok"),
            iff=_iff("is_concurrent_flush_write"),
            description=(
                "[CK-FLUSH-WRITE-CONCURRENT] M-FLUSH-WRITE-SAME-MASK/"
                "M-FLUSH-WRITE-SAME-WLINE/M-FLUSH-WRITE-DIFF 三种同拍清理与写组合"
                "均比较通过"
            ),
        ),
        CoverPointDef(
            "invalid_flush_no_side_effect",
            {"no_change": Bin.values(1)},
            iff=_iff("is_invalid_flush"),
            description=(
                "[CK-FLUSH-INVALID] M-FLUSH-INVALID maskFlushReq.valid=0 且 wvec "
                "任意时请求拍及后续空闲拍 maskOut 无变化"
            ),
        ),
    ),
    description=(
        "对应 FG-FLUSH（FC-FLUSH-LINE、FC-FLUSH-WVEC、FC-FLUSH-WRITE-CONCURRENT、"
        "FC-FLUSH-INVALID）；观察 maskFlushReq_0 的 valid/wvec 与提交后 "
        "maskOut/dataOut 快照"
    ),
)


RESET_COVERAGE = _cover_group(
    "FG-RESET",
    (
        CoverPointDef(
            "reset_mask_cleared",
            {"all_zero": Bin.values(1)},
            iff=_iff("is_idle_reset"),
            description=(
                "[CK-RESET] M-RESET-MASK-CLEAR 空闲态复位期间与释放后全部 1024 个 "
                "maskOut 位清 0"
            ),
        ),
        CoverPointDef(
            "reset_new_write",
            {"two_cycle_update": Bin.values(1)},
            iff=_iff("is_post_reset_write"),
            description=(
                "[CK-RESET] M-RESET-NEW-WRITE 复位释放后新写请求按固定两拍延迟出现"
            ),
        ),
        CoverPointDef(
            "reset_inflight_diag",
            {"cancelled": Bin.values(1)},
            iff=_iff("is_inflight_reset"),
            weight=0,
            description=(
                "[CK-RESET] M-RESET-INFLIGHT-CANCEL 诊断项：在途写/清理复位取消；"
                "合同未确认，权重 0"
            ),
        ),
    ),
    description=(
        "对应 FG-RESET（FC-RESET）；观察 reset 生效沿、maskOut 全零与复位后新写"
    ),
)


TIMING_COVERAGE = _cover_group(
    "FG-TIMING",
    (
        CoverPointDef(
            "write_capture_unchanged",
            {"unchanged": Bin.values(1)},
            iff=_iff("is_write_latency"),
            description=(
                "[CK-TIMING-LATENCY] M-LATENCY-WRITE 写请求捕获上升沿后 dataOut/"
                "maskOut 相对请求前不变"
            ),
        ),
        CoverPointDef(
            "write_commit_updated",
            {"updated": Bin.values(1)},
            iff=_iff("is_write_latency"),
            description=(
                "[CK-TIMING-LATENCY] M-LATENCY-WRITE 写请求提交上升沿后精确出现"
                "预期 data/mask 更新"
            ),
        ),
        CoverPointDef(
            "flush_capture_unchanged",
            {"unchanged": Bin.values(1)},
            iff=_iff("is_flush_latency"),
            description=(
                "[CK-TIMING-LATENCY] M-LATENCY-FLUSH 清理请求捕获上升沿后 dataOut/"
                "maskOut 相对请求前不变"
            ),
        ),
        CoverPointDef(
            "flush_commit_updated",
            {"updated": Bin.values(1)},
            iff=_iff("is_flush_latency"),
            description=(
                "[CK-TIMING-LATENCY] M-LATENCY-FLUSH 清理请求提交上升沿后精确清"
                "预期 mask 并保留 data"
            ),
        ),
        CrossDef(
            "write_phase_pair",
            ("write_capture_unchanged", "write_commit_updated"),
            iff=_iff("is_write_latency"),
            description=(
                "[CK-TIMING-LATENCY] M-LATENCY-WRITE 同一写请求捕获沿保持与提交沿"
                "更新均比较通过"
            ),
        ),
        CrossDef(
            "flush_phase_pair",
            ("flush_capture_unchanged", "flush_commit_updated"),
            iff=_iff("is_flush_latency"),
            description=(
                "[CK-TIMING-LATENCY] M-LATENCY-FLUSH 同一清理请求捕获沿保持与提交沿"
                "更新均比较通过"
            ),
        ),
        CoverPointDef(
            "back_to_back_ordered",
            {"ordered": Bin.values(1)},
            iff=_iff("is_back_to_back"),
            description=(
                "[CK-TIMING-LATENCY] M-LATENCY-NO-EARLY 背靠背请求各按固定两拍"
                "依次提交，无提前一拍或延迟一拍"
            ),
        ),
        CoverPointDef(
            "idle_stable",
            {"multi_cycle_stable": Bin.values(1)},
            iff=_iff("is_idle_window"),
            description=(
                "[CK-IDLE-STABLE] M-IDLE-STABLE 无有效请求且无在途提交时连续空闲拍 "
                "dataOut 与 maskOut 逐位保持"
            ),
        ),
        CoverPointDef(
            "known_byte_checked",
            {"matched": Bin.values(1)},
            iff=_iff("is_data_uninit"),
            description=(
                "[CK-DATA-UNINIT] M-UNINIT-KNOWN 已写字节 dataOut 与输入历史 "
                "known 账本逐字节一致"
            ),
        ),
        CoverPointDef(
            "unknown_byte_boundary",
            {"unwritten_mask_zero": Bin.values(1)},
            iff=_iff("is_data_uninit"),
            description=(
                "[CK-DATA-UNINIT] M-UNINIT-UNWRITTEN 未写字节不比较 dataOut 且对应 "
                "maskOut 必须为 0"
            ),
        ),
        CrossDef(
            "uninit_boundary_outcome",
            ("known_byte_checked", "unknown_byte_boundary"),
            iff=_iff("is_data_uninit"),
            description=(
                "[CK-DATA-UNINIT] M-UNINIT-KNOWN/M-UNINIT-UNWRITTEN 已写字节比较"
                "且未写字节 mask 为 0 同拍核对"
            ),
        ),
    ),
    description=(
        "对应 FG-TIMING（FC-TIMING-LATENCY、FC-IDLE-STABLE、FC-DATA-UNINIT）；"
        "观察捕获沿/提交沿 dataOut/maskOut 快照、连续空闲拍快照与 known 账本比较"
    ),
)


# ---------------------------------------------------------------------------
# Auxiliary self-check group (capture=False; checked through report())
# ---------------------------------------------------------------------------

SELFTEST_COVERAGE = _cover_group(
    "AUX-COVERAGE-CLASSIFICATION",
    (
        CoverPointDef(
            "mask_kind",
            {
                "zero": Bin.values("zero"),
                "single": Bin.values("single"),
                "multi": Bin.values("multi"),
                "all": Bin.values("all"),
            },
            description="合成样本核对 mask 分类函数的分桶结果",
        ),
        CoverPointDef(
            "wvec_kind",
            {
                "single": Bin.values("single"),
                "two": Bin.values("two"),
                "many": Bin.values("many"),
                "all": Bin.values("all"),
            },
            description="合成样本核对 wvec 位图分类函数的分桶结果",
        ),
        CoverPointDef(
            "lane",
            {
                "lane0": Bin.values(0),
                "lane1": Bin.values(1),
                "lane2": Bin.values(2),
                "lane3": Bin.values(3),
            },
            description="合成样本核对 vwordOffset 低位选 lane 的分桶结果",
        ),
        CoverPointDef(
            "payload_kind",
            {
                "zero": Bin.values("zero"),
                "nonzero": Bin.values("nonzero"),
            },
            description="合成样本核对 wline payload 零/非零分类",
        ),
        CoverPointDef(
            "dual_port_kind",
            {
                "diff_line": Bin.values("diff_line"),
                "diff_lane": Bin.values("diff_lane"),
                "same_lane_disjoint": Bin.values("same_lane_disjoint"),
                "same_byte_overlap": Bin.values("same_byte_overlap"),
            },
            description="合成样本核对双端口同拍请求分类",
        ),
        CoverPointDef(
            "concurrent_kind",
            {
                "same_line_partial_mask": Bin.values("same_line_partial_mask"),
                "same_line_wline": Bin.values("same_line_wline"),
                "different_line": Bin.values("different_line"),
            },
            description="合成样本核对同拍清理与写请求分类",
        ),
    ),
    description=(
        "辅助自检覆盖组：仅用于核对覆盖分类函数与采样字典的分桶，capture=False，"
        "通过 report() 局部断言；不计入正式 DUT 功能覆盖目标"
    ),
)


FORMAL_DEFINITIONS = (
    WRITE_COVERAGE,
    FLUSH_COVERAGE,
    RESET_COVERAGE,
    TIMING_COVERAGE,
)


def _write_payload() -> dict[str, Any]:
    return {
        "compared": 0,
        "is_valid_write": 0,
        "is_byte_write": 0,
        "is_wline_zero_write": 0,
        "is_wline_nonzero_write": 0,
        "is_lane_high_alias": 0,
        "is_invalid_write": 0,
        "is_dual_port_write": 0,
        "is_dual_overlap": 0,
        "is_accum_continuation": 0,
        "mask_kind": "na",
        "byte_unselected_held": 0,
        "wline_kind": "na",
        "wline_mask_kind": "na",
        "wline_other_rows_held": 0,
        "wline_nonzero_diag": 0,
        "lane": -1,
        "lane_unselected_held": 0,
        "lane_high_alias_diag": 0,
        "wvec_kind": "none",
        "wvec_unselected_held": 0,
        "invalid_write_kind": "na",
        "invalid_no_side_effect": 0,
        "dual_port_kind": "na",
        "dual_merge_ok": 0,
        "dual_overlap_diag": 0,
        "accum_kind": "na",
        "accum_preserved": 0,
    }


def _flush_payload() -> dict[str, Any]:
    return {
        "compared": 0,
        "is_standalone_flush": 0,
        "is_single_line_flush": 0,
        "is_concurrent_flush_write": 0,
        "is_invalid_flush": 0,
        "flush_wvec_kind": "none",
        "flush_wvec_unset_preserved": 0,
        "flush_line_cleared": 0,
        "flush_line_data_preserved": 0,
        "flush_line_other_preserved": 0,
        "concurrent_kind": "na",
        "concurrent_result_ok": 0,
        "invalid_flush_no_side_effect": 0,
    }


def _reset_payload() -> dict[str, Any]:
    return {
        "compared": 0,
        "is_idle_reset": 0,
        "is_post_reset_write": 0,
        "is_inflight_reset": 0,
        "reset_mask_cleared": 0,
        "reset_new_write": 0,
        "reset_inflight_diag": 0,
    }


def _timing_payload() -> dict[str, Any]:
    return {
        "compared": 0,
        "is_write_latency": 0,
        "is_flush_latency": 0,
        "is_back_to_back": 0,
        "is_idle_window": 0,
        "is_data_uninit": 0,
        "write_capture_unchanged": 0,
        "write_commit_updated": 0,
        "flush_capture_unchanged": 0,
        "flush_commit_updated": 0,
        "back_to_back_ordered": 0,
        "idle_stable": 0,
        "known_byte_checked": 0,
        "unknown_byte_boundary": 0,
    }


class SbufferDataCoverage:
    """Transaction-level sampling entry for the SbufferData formal groups."""

    def __init__(self, instance_prefix: str = "") -> None:
        prefix = f"{instance_prefix}." if instance_prefix else ""
        self.write = WRITE_COVERAGE.instantiate(f"{prefix}FG-WRITE")
        self.flush = FLUSH_COVERAGE.instantiate(f"{prefix}FG-FLUSH")
        self.reset = RESET_COVERAGE.instantiate(f"{prefix}FG-RESET")
        self.timing = TIMING_COVERAGE.instantiate(f"{prefix}FG-TIMING")
        self.groups = (self.write, self.flush, self.reset, self.timing)

    def report(self) -> dict[str, Any]:
        return {group.instance: group.report() for group in self.groups}

    def _sample_timing(self, payload: dict[str, Any]) -> None:
        self.timing.sample(payload, details=False)

    def sample_write(
        self,
        *,
        valid: bool,
        wvec: int,
        mask: int,
        data: int,
        vword_offset: int,
        wline: bool,
        compared: bool = True,
        capture_unchanged: bool | None = None,
        commit_updated: bool | None = None,
        unselected_preserved: bool | None = None,
        other_rows_preserved: bool | None = None,
        lane_unselected_preserved: bool | None = None,
        wline_other_rows_preserved: bool | None = None,
        invalid_no_side_effect: bool | None = None,
        prior_row_mask: int = 0,
        prior_lane_mask: int = 0,
        accum_preserved: bool | None = None,
        back_to_back: bool = False,
        back_to_back_ordered: bool | None = None,
    ) -> None:
        """Sample one single-port writeReq transaction after comparison.

        Call after the consumer path compared the capture/commit snapshots with
        the independent input-history model.  Result flags left as None
        do not count as verified result bins.
        """
        payload = _write_payload()
        payload["compared"] = 1 if compared else 0
        wvec_v = int(wvec) & FULL_MASK
        mask_v = int(mask) & FULL_MASK
        data_v = int(data)
        offset_v = int(vword_offset)
        if not valid:
            payload["is_invalid_write"] = 1
            payload["invalid_write_kind"] = "wline_one" if wline else "wline_zero"
            payload["invalid_no_side_effect"] = (
                1 if (compared and invalid_no_side_effect) else 0
            )
        else:
            payload["is_valid_write"] = 1
            payload["wvec_kind"] = classify_wvec(wvec_v)
            if wvec_v not in (0, FULL_MASK):
                payload["wvec_unselected_held"] = (
                    1 if (compared and other_rows_preserved) else 0
                )
            elif wvec_v == FULL_MASK:
                # No unselected rows exist; keep the bin unmatched.
                payload["wvec_unselected_held"] = 0
            if wline:
                if data_v == 0:
                    payload["is_wline_zero_write"] = 1
                    payload["wline_kind"] = "line_zero_payload"
                    payload["wline_mask_kind"] = "zero" if mask_v == 0 else "nonzero"
                    payload["wline_other_rows_held"] = (
                        1 if (compared and wline_other_rows_preserved) else 0
                    )
                else:
                    payload["is_wline_nonzero_write"] = 1
                    payload["wline_kind"] = "line_nonzero_payload"
                    payload["wline_nonzero_diag"] = 1 if compared else 0
            else:
                payload["is_byte_write"] = 1
                payload["wline_kind"] = "byte_mask"
                payload["mask_kind"] = classify_mask(mask_v)
                payload["byte_unselected_held"] = (
                    1 if (compared and unselected_preserved) else 0
                )
                payload["lane"] = lane_of(offset_v)
                payload["lane_unselected_held"] = (
                    1 if (compared and lane_unselected_preserved) else 0
                )
                if (offset_v >> 2) != 0:
                    payload["is_lane_high_alias"] = 1
                    payload["lane_high_alias_diag"] = 1 if compared else 0
                if (int(prior_row_mask) & FULL_MASK) != 0:
                    payload["is_accum_continuation"] = 1
                    payload["accum_kind"] = classify_accum(
                        prior_row_mask, prior_lane_mask, mask_v
                    )
                    payload["accum_preserved"] = (
                        1 if (compared and accum_preserved) else 0
                    )
        self.write.sample(payload, details=False)

        if valid and (capture_unchanged is not None or commit_updated is not None):
            timing = _timing_payload()
            timing["compared"] = 1 if compared else 0
            timing["is_write_latency"] = 1
            timing["write_capture_unchanged"] = (
                1 if (compared and capture_unchanged) else 0
            )
            timing["write_commit_updated"] = (
                1 if (compared and commit_updated) else 0
            )
            if back_to_back:
                timing["is_back_to_back"] = 1
                timing["back_to_back_ordered"] = (
                    1 if (compared and back_to_back_ordered) else 0
                )
            self._sample_timing(timing)

    def sample_dual_port(
        self,
        port0: Mapping[str, Any],
        port1: Mapping[str, Any],
        *,
        compared: bool = True,
        dual_merge_ok: bool | None = None,
        capture_unchanged: bool | None = None,
        commit_updated: bool | None = None,
    ) -> None:
        """Sample two same-cycle writeReq requests after merged comparison."""
        payload = _write_payload()
        payload["compared"] = 1 if compared else 0
        kind = classify_dual_port(port0, port1)
        if kind == "same_byte_overlap":
            payload["is_dual_overlap"] = 1
            payload["dual_overlap_diag"] = 1 if compared else 0
        else:
            payload["is_dual_port_write"] = 1
            payload["dual_port_kind"] = kind
            payload["dual_merge_ok"] = 1 if (compared and dual_merge_ok) else 0
        self.write.sample(payload, details=False)

        if capture_unchanged is not None or commit_updated is not None:
            timing = _timing_payload()
            timing["compared"] = 1 if compared else 0
            timing["is_write_latency"] = 1
            timing["write_capture_unchanged"] = (
                1 if (compared and capture_unchanged) else 0
            )
            timing["write_commit_updated"] = (
                1 if (compared and commit_updated) else 0
            )
            self._sample_timing(timing)

    def sample_flush(
        self,
        *,
        valid: bool,
        wvec: int,
        compared: bool = True,
        concurrent_write: Mapping[str, Any] | None = None,
        mask_cleared: bool | None = None,
        data_preserved: bool | None = None,
        other_lines_preserved: bool | None = None,
        unset_lines_preserved: bool | None = None,
        concurrent_result_ok: bool | None = None,
        invalid_no_side_effect: bool | None = None,
        capture_unchanged: bool | None = None,
        commit_updated: bool | None = None,
    ) -> None:
        """Sample one maskFlushReq transaction (standalone, concurrent, invalid)."""
        payload = _flush_payload()
        payload["compared"] = 1 if compared else 0
        wvec_v = int(wvec) & FULL_MASK
        if not valid:
            payload["is_invalid_flush"] = 1
            payload["invalid_flush_no_side_effect"] = (
                1 if (compared and invalid_no_side_effect) else 0
            )
        elif concurrent_write is not None:
            payload["is_concurrent_flush_write"] = 1
            payload["concurrent_kind"] = classify_concurrent(
                wvec_v,
                int(concurrent_write.get("wvec", 0)),
                int(concurrent_write.get("wline", 0)),
                int(concurrent_write.get("mask", 0)),
            )
            payload["concurrent_result_ok"] = (
                1 if (compared and concurrent_result_ok) else 0
            )
        else:
            payload["is_standalone_flush"] = 1
            kind = classify_wvec(wvec_v)
            payload["flush_wvec_kind"] = kind
            if kind == "single":
                payload["is_single_line_flush"] = 1
                payload["flush_line_cleared"] = (
                    1 if (compared and mask_cleared) else 0
                )
                payload["flush_line_data_preserved"] = (
                    1 if (compared and data_preserved) else 0
                )
                payload["flush_line_other_preserved"] = (
                    1 if (compared and other_lines_preserved) else 0
                )
            if wvec_v != FULL_MASK:
                payload["flush_wvec_unset_preserved"] = (
                    1 if (compared and unset_lines_preserved) else 0
                )
        self.flush.sample(payload, details=False)

        if valid and (capture_unchanged is not None or commit_updated is not None):
            timing = _timing_payload()
            timing["compared"] = 1 if compared else 0
            timing["is_flush_latency"] = 1
            timing["flush_capture_unchanged"] = (
                1 if (compared and capture_unchanged) else 0
            )
            timing["flush_commit_updated"] = (
                1 if (compared and commit_updated) else 0
            )
            self._sample_timing(timing)

    def sample_reset(
        self,
        *,
        kind: str,
        compared: bool = True,
        mask_all_zero: bool | None = None,
        post_reset_write_two_cycle: bool | None = None,
        inflight_cancelled: bool | None = None,
    ) -> None:
        """Sample a reset observation: idle reset, post-reset write, or inflight."""
        payload = _reset_payload()
        payload["compared"] = 1 if compared else 0
        if kind == "idle":
            payload["is_idle_reset"] = 1
            payload["reset_mask_cleared"] = 1 if (compared and mask_all_zero) else 0
        elif kind == "post_reset_write":
            payload["is_post_reset_write"] = 1
            payload["reset_new_write"] = (
                1 if (compared and post_reset_write_two_cycle) else 0
            )
        elif kind == "inflight":
            payload["is_inflight_reset"] = 1
            payload["reset_inflight_diag"] = (
                1 if (compared and inflight_cancelled) else 0
            )
        else:
            raise ValueError(f"unknown reset sample kind: {kind!r}")
        self.reset.sample(payload, details=False)

    def sample_idle(
        self,
        *,
        stable: bool,
        compared: bool = True,
    ) -> None:
        """Sample a multi-cycle idle stability window."""
        timing = _timing_payload()
        timing["compared"] = 1 if compared else 0
        timing["is_idle_window"] = 1
        timing["idle_stable"] = 1 if (compared and stable) else 0
        self._sample_timing(timing)

    def sample_data_uninit(
        self,
        *,
        known_byte_matched: bool,
        unknown_mask_zero: bool,
        compared: bool = True,
    ) -> None:
        """Sample the known/unknown data byte boundary comparison."""
        timing = _timing_payload()
        timing["compared"] = 1 if compared else 0
        timing["is_data_uninit"] = 1
        timing["known_byte_checked"] = 1 if (compared and known_byte_matched) else 0
        timing["unknown_byte_boundary"] = 1 if (compared and unknown_mask_zero) else 0
        self._sample_timing(timing)


def build_coverage(instance_prefix: str = "") -> SbufferDataCoverage:
    """Create the formal coverage instances for one environment/test run."""
    return SbufferDataCoverage(instance_prefix)


def instantiate_selftest(instance: str = "AUX-COVERAGE-CLASSIFICATION"):
    """Instantiate the auxiliary classification self-check group."""
    return SELFTEST_COVERAGE.instantiate(instance, capture=False)


__all__ = [
    "FULL_MASK",
    "ROW_COUNT",
    "LANE_COUNT",
    "BYTE_COUNT",
    "classify_mask",
    "classify_wvec",
    "lane_of",
    "payload_kind",
    "classify_dual_port",
    "classify_accum",
    "classify_concurrent",
    "WRITE_COVERAGE",
    "FLUSH_COVERAGE",
    "RESET_COVERAGE",
    "TIMING_COVERAGE",
    "SELFTEST_COVERAGE",
    "FORMAL_DEFINITIONS",
    "SbufferDataCoverage",
    "build_coverage",
    "instantiate_selftest",
]
