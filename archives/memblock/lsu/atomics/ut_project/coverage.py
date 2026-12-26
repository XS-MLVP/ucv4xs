"""Functional coverage model for the AtomicsUnit DUT.

The formal cover groups below are organized by the design-spec function groups
(FG-*) and associate every coverage point or cross with the checkpoints (CK-*)
declared in ut_project/docs/spec/design/AtomicsUnit.md and
ut_project/docs/spec/verification/AtomicsUnit.md.

Counting sources:
- Formal groups sample immutable transaction/event snapshots captured from the
  real DUT pins by the environment Monitor on the same consumption path used for
  comparison.  Coverage counts observed attributes only; it never replaces the
  independent expected-value comparison or the completion obligation.
- `NOT_APPLICABLE` is the default payload value for points not involved in a
  particular sampling call; it matches no bin, so partial event sampling never
  manufactures a hit for an unrelated point.
- The auxiliary selftest group uses `capture=False` and is isolated from formal
  DUT functional coverage.  Its local hits are checked with `report()` in
  selftest cases only.

Sampling entries are declared in `GROUP_META` below.  Each formal group is a
manual-sampling group: the environment Monitor calls `sample_<fg>(...)` from the
unique comparison/observation path after capturing the relevant DUT snapshot.
No formal group is bound to a signal/Execution automatically, so one formal
instance is not shared with a second sampling mode.
"""

from __future__ import annotations

from typing import Any, Mapping

from toffee import Bin, CoverGroupDef, CoverPointDef, CrossDef

CONTRACT = "AtomicsUnit.functional-coverage/v1"
NOT_APPLICABLE = "__not_sampled__"


def _bins(*names: str) -> dict[str, Any]:
    """Create one exact-value bin per named categorical value."""
    return {name: Bin.values(name) for name in names}


def _int_bins(names: Mapping[str, int]) -> dict[str, Any]:
    return {name: Bin.values(value) for name, value in names.items()}


# ---------------------------------------------------------------------------
# FG-ACCEPT: sta acceptance (CK-ACCEPT-IN) and std operand collection (CK-ACCEPT-STD)
# ---------------------------------------------------------------------------

FG_ACCEPT = CoverGroupDef(
    "FG-ACCEPT",
    (
        CoverPointDef(
            "accept_event",
            _bins(
                "idle_accept",
                "busy_reject",
                "q_second_accept",
                "q_ready_closed",
                "busy_then_next",
            ),
            description=(
                "[CK-ACCEPT-IN] 实际观察的 sta 接受/拒绝事件：采样自 io_in.valid&&io_in.ready "
                "握手与 ready 电平时序快照（s_invalid 空闲接受、活跃非 AMOCAS.Q 拒绝、"
                "AMOCAS.Q 第二 sta 接受与关闭、等待后回到空闲再接受）。"
            ),
        ),
        CoverPointDef(
            "accept_op",
            _bins("lr", "sc", "amo", "amocas_narrow", "amocas_q"),
            description=(
                "[CK-ACCEPT-IN] 实际被接受的 sta 操作类别：采样自 io_in 握手快照的 "
                "fuOpType 解码结果。"
            ),
        ),
        CoverPointDef(
            "accept_size",
            _bins("b", "h", "w", "d", "q"),
            description=(
                "[CK-ACCEPT-IN] 实际被接受的 sta 操作数宽度：采样自 io_in 握手快照的 "
                "fuOpType 尺寸编码。"
            ),
        ),
        CoverPointDef(
            "accept_latch_scope",
            _bins("single_pdest", "dual_pdest"),
            description=(
                "[CK-ACCEPT-IN] 接受时锁存目标范围：采样自后续 toIntRf.pdest 与 "
                "dtlb.request 字段观察，区分单 pdest1 与 AMOCAS.Q 的 pdest1/pdest2 双锁存。"
            ),
        ),
        CoverPointDef(
            "std_collection",
            _bins(
                "single_slot0",
                "cas_d_dual_same_cycle",
                "cas_d_split_cycles",
                "cas_q_four_slots",
                "cas_q_partial_same_cycle",
                "lr_data_absent_at_req",
            ),
            description=(
                "[CK-ACCEPT-STD] 实际观察的 std 收集方式：采样自 io_storeDataIn_0/1 "
                "有效路/拍号与请求首现拍号快照（单槽、CAS-D 同拍/分拍、CAS-Q 四槽、LR 无 std 先请求）。"
            ),
        ),
        CoverPointDef(
            "std_slot_count",
            _bins("slot_count_1", "slot_count_2", "slot_count_4"),
            description=(
                "[CK-ACCEPT-STD] 达到 data_valid 所需的合法 std 槽数：采样自实际操作类别 "
                "与接受 std 数量观察。"
            ),
        ),
        CoverPointDef(
            "std_broadcast_size",
            _bins("b", "h", "w", "d", "q"),
            description=(
                "[CK-ACCEPT-STD] 操作数收集后请求广播的尺寸：采样自实际 dcache_req "
                "握手快照的 amo_data/amo_cmp 与操作尺寸。"
            ),
        ),
        CoverPointDef(
            "std_gate_timing",
            _bins(
                "nonlr_wait_before_data_valid",
                "nonlr_req_after_data_valid_delay",
                "lr_req_independent_of_std",
            ),
            description=(
                "[CK-ACCEPT-STD] std 数据使能与请求时序：采样自 std 到达拍与 "
                "io_dcache_req.valid 首现拍的真实监测序列。"
            ),
        ),
    ),
    (
        CrossDef(
            "accept_op_x_size",
            ("accept_op", "accept_size"),
            include=(
                ("lr", "b"), ("lr", "h"), ("lr", "w"), ("lr", "d"), ("lr", "q"),
                ("sc", "b"), ("sc", "h"), ("sc", "w"), ("sc", "d"), ("sc", "q"),
                ("amo", "b"), ("amo", "h"), ("amo", "w"), ("amo", "d"), ("amo", "q"),
                ("amocas_narrow", "b"), ("amocas_narrow", "h"),
                ("amocas_narrow", "w"), ("amocas_narrow", "d"),
                ("amocas_q", "q"),
            ),
            description=(
                "[CK-ACCEPT-IN] 被接受 sta 的操作类别 × 尺寸交叉：采样自接受握手快照。"
            ),
        ),
        CrossDef(
            "std_collection_x_broadcast_size",
            ("std_collection", "std_broadcast_size"),
            include=(
                ("single_slot0", "b"), ("single_slot0", "h"),
                ("single_slot0", "w"), ("single_slot0", "d"), ("single_slot0", "q"),
                ("cas_d_dual_same_cycle", "b"), ("cas_d_dual_same_cycle", "h"),
                ("cas_d_dual_same_cycle", "w"), ("cas_d_dual_same_cycle", "d"),
                ("cas_d_split_cycles", "b"), ("cas_d_split_cycles", "h"),
                ("cas_d_split_cycles", "w"), ("cas_d_split_cycles", "d"),
                ("cas_q_four_slots", "q"), ("cas_q_partial_same_cycle", "q"),
            ),
            description=(
                "[CK-ACCEPT-STD] std 收集方式 × 请求广播尺寸交叉：采样自实际 std 与请求快照。"
            ),
        ),
    ),
    goal=100.0,
    description=(
        "FG-ACCEPT (FC-ACCEPT-IN, FC-ACCEPT-STD). 观察 io_in 握手、io_storeDataIn_0/1 "
        "有效事件、后续 dtlb/dcache 请求与 toRob/toIntRf 写回的身份/时序。"
    ),
)

# ---------------------------------------------------------------------------
# FG-TLB: dtlb request/response and sbuffer flush
# ---------------------------------------------------------------------------

FG_TLB = CoverGroupDef(
    "FG-TLB",
    (
        CoverPointDef(
            "dtlb_req_cmd",
            _bins("atom_read", "atom_write"),
            description=(
                "[CK-TLB-REQ] 实际 dtlb 请求命令：采样自 io_dtlb_req 有效拍快照的 cmd 解码 "
                "（LR=atom_read，其他=atom_write）。"
            ),
        ),
        CoverPointDef(
            "dtlb_req_response_filter",
            _bins(
                "clean_nonmiss",
                "first_resp_ignored",
                "miss_polled",
                "first_resp_and_miss",
            ),
            description=(
                "[CK-TLB-REQ] 实际 dtlb 响应过滤路径：采样自请求状态内 io_dtlb_resp 有效拍"
                "序列与状态推进/保持观察（首拍忽略、miss 保持、最终非 miss 接受）。"
            ),
        ),
        CoverPointDef(
            "dtlb_req_timing_contract",
            {"full_timing_contract": Bin.values(7)},
            description=(
                "[CK-TLB-REQ] dtlb 请求时序契约位图（bit0 接受后下一拍 valid、bit1 保持至最终"
                "非 miss、bit2 离开请求状态后 valid=0）：采样自逐拍端口快照的观察结果。"
            ),
        ),
        CoverPointDef(
            "tlb_align_size",
            _bins("b", "h", "w", "d", "q"),
            description=(
                "[CK-TLB-RESP] dtlb 非 miss 响应对应的操作尺寸：采样自当前事务 fuOpType "
                "与响应拍快照。"
            ),
        ),
        CoverPointDef(
            "tlb_align_result",
            _bins("aligned", "misaligned_load", "misaligned_store"),
            description=(
                "[CK-TLB-RESP] 实际对齐判定结果：采样自地址低位的尺寸对齐观察，以及后续 "
                "toRob 的异常位 4/6 实际置位快照。"
            ),
        ),
        CoverPointDef(
            "tlb_excp_field",
            _bins(
                "none",
                "pf_ld",
                "pf_st",
                "af_ld",
                "af_st",
                "gpf_ld",
                "gpf_st",
                "multiple",
            ),
            description=(
                "[CK-TLB-RESP] dtlb 响应 excp_0 字段的实际组合：采样自 io_dtlb_resp 非 miss "
                "响应快照中的 pf/af/gpf 各 ld/st 位。"
            ),
        ),
        CoverPointDef(
            "tlb_excp_op",
            _bins("lr", "nonlr"),
            description=(
                "[CK-TLB-RESP] 异常响应事务的操作侧：采样自当前事务 fuOpType 分类。"
            ),
        ),
        CoverPointDef(
            "tlb_excp_route",
            _bins("tlb_exc_skip_cache", "clean_cache_flow"),
            description=(
                "[CK-TLB-RESP] 响应异常后的实际完成路径：采样自是否出现 io_dcache_req.valid "
                "与 toRob 完成快照（异常跳过缓存请求，干净响应进入缓存请求）。"
            ),
        ),
        CoverPointDef(
            "tlb_resp_derivation",
            _bins("normal_addr_derivation_match", "exception_info_fields_match"),
            description=(
                "[CK-TLB-RESP] 响应字段派生观察：采样自实际 dcache_req addr/vaddr/word_idx "
                "与 io_exceptionInfo 有效拍 robIdx/vaddr/gpaddr/isForVSnonLeafPTE 快照。"
            ),
        ),
        CoverPointDef(
            "tlb_exinfo_vs_nonleaf_pte",
            _bins("vs_nonleaf_zero", "vs_nonleaf_one"),
            description=(
                "[CK-TLB-RESP] 响应 isForVSnonLeafPTE 实际值：采样自 io_exceptionInfo 有效拍 "
                "与 io_dtlb_resp 快照。"
            ),
        ),
        CoverPointDef(
            "sbuf_flush_site_mask",
            _int_bins(
                {
                    "none_empty": 0,
                    "tlb_only": 1,
                    "pm_only": 2,
                    "wait_only": 4,
                    "tlb_pm": 3,
                    "tlb_pm_wait": 7,
                }
            ),
            description=(
                "[CK-SBUF-FLUSH] flush_sbuffer.valid 实际出现的状态位图（bit0 tlb 状态、"
                "bit1 pm 状态、bit2 wait 状态）：采样自逐拍 io_flush_sbuffer.valid/empty "
                "与状态可观察序列的快照。"
            ),
        ),
        CoverPointDef(
            "sbuf_path",
            _bins("empty_direct", "wait_then_req"),
            description=(
                "[CK-SBUF-FLUSH] 实际 sbuffer 清空路径：采样自 io_flush_sbuffer.empty 在 "
                "s_pm 采样结果与是否经过 wait 状态后发起 dcache 请求的拍号观察。"
            ),
        ),
        CoverPointDef(
            "sbuf_op",
            _bins("lr", "amo"),
            description=(
                "[CK-SBUF-FLUSH] 经过冲刷路径的操作类别：采样自当前事务操作分类。"
            ),
        ),
    ),
    (
        CrossDef(
            "dtlb_req_cmd_x_filter",
            ("dtlb_req_cmd", "dtlb_req_response_filter"),
            description=(
                "[CK-TLB-REQ] dtlb 请求命令 × 响应过滤路径交叉：采样自实际请求/响应序列快照。"
            ),
        ),
        CrossDef(
            "tlb_align_size_x_result",
            ("tlb_align_size", "tlb_align_result"),
            include=(
                ("b", "aligned"),
                ("h", "aligned"), ("w", "aligned"), ("d", "aligned"), ("q", "aligned"),
                ("h", "misaligned_load"), ("w", "misaligned_load"),
                ("d", "misaligned_load"), ("q", "misaligned_load"),
                ("h", "misaligned_store"), ("w", "misaligned_store"),
                ("d", "misaligned_store"), ("q", "misaligned_store"),
            ),
            description=(
                "[CK-TLB-RESP] 操作尺寸 × 对齐结果交叉：采样自实际地址与异常输出快照。"
            ),
        ),
        CrossDef(
            "tlb_excp_field_x_op",
            ("tlb_excp_field", "tlb_excp_op"),
            description=(
                "[CK-TLB-RESP] dtlb 异常字段组合 × 操作侧交叉：采样自实际响应与写回快照。"
            ),
        ),
        CrossDef(
            "sbuf_path_x_op",
            ("sbuf_path", "sbuf_op"),
            description=(
                "[CK-SBUF-FLUSH] sbuffer 路径 × 操作类别交叉：采样自实际冲刷与请求拍号快照。"
            ),
        ),
    ),
    goal=100.0,
    description=(
        "FG-TLB (FC-TLB-REQ, FC-TLB-RESP, FC-SBUF-FLUSH). 观察 io_dtlb_req/io_dtlb_resp、"
        "io_flush_sbuffer、后续 dcache_req 与异常/exceptionInfo 输出快照。"
    ),
)

# ---------------------------------------------------------------------------
# FG-PM-EXC: PM classification, cache error exceptions, redirect
# ---------------------------------------------------------------------------

FG_PM_EXC = CoverGroupDef(
    "FG-PM-EXC",
    (
        CoverPointDef(
            "pm_pbmt",
            _int_bins({"pma": 0, "nc": 1, "io": 2, "other": 3}),
            description=(
                "[CK-PM-CLASS] 进入 s_pm 时实际锁存的 pbmt 值：采样自 io_dtlb_resp 非 miss "
                "响应快照的 pbmt_0 字段。"
            ),
        ),
        CoverPointDef(
            "pm_pmp_mmio",
            {"mmio_0": Bin.values(0), "mmio_1": Bin.values(1)},
            description=(
                "[CK-PM-CLASS] s_pm 采样时 io_pmpResp.mmio 实际值：采样自端口电平快照。"
            ),
        ),
        CoverPointDef(
            "pm_pmp_ld",
            {"ld_0": Bin.values(0), "ld_1": Bin.values(1)},
            description=(
                "[CK-PM-CLASS] s_pm 采样时 io_pmpResp.ld 实际值：采样自端口电平快照。"
            ),
        ),
        CoverPointDef(
            "pm_pmp_st",
            {"st_0": Bin.values(0), "st_1": Bin.values(1)},
            description=(
                "[CK-PM-CLASS] s_pm 采样时 io_pmpResp.st 实际值：采样自端口电平快照。"
            ),
        ),
        CoverPointDef(
            "pm_pa_fault",
            _bins("none", "load_only", "store_only", "both"),
            description=(
                "[CK-PM-CLASS] PA 访问错误实际归类：采样自 toRob 异常稀疏位 5/7 的实际置位"
                "快照（无、仅 load、仅 store、两者）。"
            ),
        ),
        CoverPointDef(
            "pm_pa_op",
            _bins("lr", "nonlr"),
            description=(
                "[CK-PM-CLASS] PA 访问错误归属的操作侧：采样自当前事务 fuOpType 分类。"
            ),
        ),
        CoverPointDef(
            "pm_route",
            _bins(
                "normal_cache_flow",
                "skip_tlb_exception",
                "skip_align_exception",
                "skip_pa_exception",
                "skip_breakpoint",
            ),
            description=(
                "[CK-PM-CLASS] s_pm 实际选定的完成路径：采样自是否出现 io_dcache_req 与 "
                "toRob 完成/异常/trigger 快照。"
            ),
        ),
        CoverPointDef(
            "pm_is_mmio",
            _bins("not_mmio", "mmio"),
            description=(
                "[CK-PM-CLASS] 实际 toRob debugInfo_isMMIO 输出：采样自 toRob 有效拍字段快照。"
            ),
        ),
        CoverPointDef(
            "pm_exc_cause",
            _bins("none", "tlb_va", "align", "pa", "trigger_bp", "multiple"),
            description=(
                "[CK-PM-CLASS] 进入 s_pm 时存在的异常/跳过原因实际组合：采样自 dtlb 响应、"
                "pmp/pbmt 输入与实际异常输出快照。"
            ),
        ),
        CoverPointDef(
            "pm_trigger_latch",
            _bins("no_hit_0xF", "action1_0x1", "actionA_0xA"),
            description=(
                "[CK-PM-CLASS] s_pm 锁存到 toRob 的 trigger/breakPoint 实际组合：采样自 "
                "toRob 有效拍 trigger 字段与异常位 3 快照。"
            ),
        ),
        CoverPointDef(
            "cache_error_enable",
            {"enable_0": Bin.values(0), "enable_1": Bin.values(1)},
            description=(
                "[CK-CACHE-EXC] 缓存响应锁存拍 io_csrCtrl.cacheErrorEnable 实际值：采样自 "
                "该拍端口电平快照。"
            ),
        ),
        CoverPointDef(
            "cache_error_resp",
            _bins(
                "clean",
                "denied_only",
                "corrupt_only",
                "error_only",
                "denied_plus_other",
                "corrupt_and_error",
            ),
            description=(
                "[CK-CACHE-EXC] 缓存非 miss 响应错误字段实际组合：采样自 io_dcache_resp "
                "快照的 error/tl_denied/tl_corrupt 位。"
            ),
        ),
        CoverPointDef(
            "cache_error_op",
            _bins("lr", "nonlr"),
            description=(
                "[CK-CACHE-EXC] 缓存错误归属的操作侧：采样自当前事务 fuOpType 分类。"
            ),
        ),
        CoverPointDef(
            "cache_error_exc_bits",
            _bins("none", "load_access_fault", "store_access_fault", "hardware_error"),
            description=(
                "[CK-CACHE-EXC] 缓存响应后实际 toRob 异常位 5/7/19 组合：采样自 toRob "
                "有效拍异常稀疏向量快照。"
            ),
        ),
        CoverPointDef(
            "redirect_event",
            _bins(
                "exinfo_held_no_redirect",
                "exinfo_cleared_after_redirect",
                "redirect_without_exinfo",
            ),
            description=(
                "[CK-REDIRECT] io_exceptionInfo.valid 与 io_redirect.valid 的实际时序事件："
                "采样自逐拍 exceptionInfo.valid/redirect.valid 快照。"
            ),
        ),
        CoverPointDef(
            "redirect_exception_kind",
            _bins(
                "misaligned",
                "page_fault",
                "access_fault",
                "guest_page_fault",
                "breakpoint",
            ),
            description=(
                "[CK-REDIRECT] 异常路径实际异常来源类别：采样自当前事务异常位与响应字段"
                "快照（用于 exceptionInfo bits 核对）。"
            ),
        ),
    ),
    (
        CrossDef(
            "pm_pbmt_x_mmio",
            ("pm_pbmt", "pm_pmp_mmio"),
            description=(
                "[CK-PM-CLASS] pbmt × pmp.mmio 交叉：采样自实际响应/端口电平快照。"
            ),
        ),
        CrossDef(
            "pm_pa_fault_x_op",
            ("pm_pa_fault", "pm_pa_op"),
            include=(
                ("none", "lr"), ("none", "nonlr"),
                ("load_only", "lr"),
                ("store_only", "lr"), ("store_only", "nonlr"),
                ("both", "lr"), ("both", "nonlr"),
            ),
            description=(
                "[CK-PM-CLASS] PA 访问错误归类 × 操作侧交叉：采样自实际异常位与请求分类快照。"
            ),
        ),
        CrossDef(
            "pm_pbmt_x_is_mmio",
            ("pm_pbmt", "pm_is_mmio"),
            include=(
                ("pma", "not_mmio"), ("pma", "mmio"),
                ("nc", "not_mmio"), ("io", "mmio"), ("other", "not_mmio"),
            ),
            description=(
                "[CK-PM-CLASS] PBMT 编码 × 实际 isMMIO 输出交叉：采样自响应与 toRob 快照。"
            ),
        ),
        CrossDef(
            "cache_error_enable_x_resp_x_op",
            ("cache_error_enable", "cache_error_resp", "cache_error_op"),
            description=(
                "[CK-CACHE-EXC] cacheErrorEnable × 响应错误组合 × 操作侧交叉：采样自实际"
                "响应、CSR 与操作分类快照。"
            ),
        ),
        CrossDef(
            "cache_error_exc_bits_x_op",
            ("cache_error_exc_bits", "cache_error_op"),
            include=(
                ("none", "lr"), ("none", "nonlr"),
                ("load_access_fault", "lr"),
                ("store_access_fault", "nonlr"),
                ("hardware_error", "lr"), ("hardware_error", "nonlr"),
            ),
            description=(
                "[CK-CACHE-EXC] 实际异常位归类 × 操作侧交叉：采样自 toRob 异常向量快照。"
            ),
        ),
        CrossDef(
            "redirect_exception_kind_x_event",
            ("redirect_exception_kind", "redirect_event"),
            include=(
                ("misaligned", "exinfo_held_no_redirect"),
                ("misaligned", "exinfo_cleared_after_redirect"),
                ("page_fault", "exinfo_held_no_redirect"),
                ("page_fault", "exinfo_cleared_after_redirect"),
                ("access_fault", "exinfo_held_no_redirect"),
                ("access_fault", "exinfo_cleared_after_redirect"),
                ("guest_page_fault", "exinfo_held_no_redirect"),
                ("guest_page_fault", "exinfo_cleared_after_redirect"),
                ("breakpoint", "exinfo_held_no_redirect"),
                ("breakpoint", "exinfo_cleared_after_redirect"),
            ),
            description=(
                "[CK-REDIRECT] 异常来源类别 × exceptionInfo 保持/清除事件交叉：采样自"
                "异常写回与 redirect 时序快照。"
            ),
        ),
    ),
    goal=100.0,
    description=(
        "FG-PM-EXC (FC-PM-CLASS, FC-CACHE-EXC, FC-REDIRECT). 观察 io_dtlb_resp、io_pmpResp、"
        "io_csrCtrl、io_dcache_resp、toRob 异常/MMIO/trigger 与 exceptionInfo 快照。"
    ),
)

# ---------------------------------------------------------------------------
# FG-TRIGGER: trigger configuration and matching
# ---------------------------------------------------------------------------

FG_TRIGGER = CoverGroupDef(
    "FG-TRIGGER",
    (
        CoverPointDef(
            "trigger_cfg_group",
            _int_bins({"group0": 0, "group1": 1, "group2": 2, "group3": 3}),
            description=(
                "[CK-TRIGGER-CFG] tUpdate.valid 写入的触发组编号：采样自 io_csrCtrl."
                "memTrigger.tUpdate.addr 实际写入拍快照。"
            ),
        ),
        CoverPointDef(
            "trigger_cfg_effect",
            _bins(
                "isolated_group_write_effect",
                "other_group_preserved",
                "write_effective_next_cycle",
                "write_cycle_old_value",
                "enable_delay_old_value",
                "enable_next_cycle_new_value",
            ),
            description=(
                "[CK-TRIGGER-CFG] 触发配置写入/使能延迟的实际观察：采样自 tUpdate 写拍、"
                "tEnableVec 变化拍及下一拍实际匹配/trigger 输出快照。"
            ),
        ),
        CoverPointDef(
            "trigger_cfg_match_type",
            _int_bins({"mt0": 0, "mt2": 2, "mt3": 3}),
            description=(
                "[CK-TRIGGER-MATCH] 实际参与匹配的配置 matchType：采样自写入并被匹配观察的"
                "触发配置快照。"
            ),
        ),
        CoverPointDef(
            "trigger_cmp_boundary",
            _bins("equal", "greater", "less"),
            description=(
                "[CK-TRIGGER-MATCH] fullva[49:0] 与 tdata2[49:0] 的实际比较关系：采样自"
                "响应拍地址与配置快照。"
            ),
        ),
        CoverPointDef(
            "trigger_hit_branch",
            _bins("store_hit_only", "load_hit_only", "both_hit", "no_hit"),
            description=(
                "[CK-TRIGGER-MATCH] store/load 触发分支实际命中结果：采样自操作类别与"
                "匹配配置推导出的实际匹配事件观察。"
            ),
        ),
        CoverPointDef(
            "trigger_op_class",
            _bins("lr", "sc", "amo", "amocas"),
            description=(
                "[CK-TRIGGER-MATCH] 触发匹配事务的实际操作类别：采样自 fuOpType 分类。"
            ),
        ),
        CoverPointDef(
            "trigger_mask_condition",
            _bins(
                "select_blocks",
                "debug_mode_blocks",
                "tEnableVec_blocks",
                "enabled_allows",
            ),
            description=(
                "[CK-TRIGGER-MATCH] 实际屏蔽/放行条件：采样自 select/debugMode/tEnableVec "
                "输入快照与匹配/不匹配观察。"
            ),
        ),
        CoverPointDef(
            "trigger_action_result",
            _bins(
                "action1_0x1",
                "action0_bp_0xA",
                "action0_nobp_0xF",
                "no_hit_0xF",
            ),
            description=(
                "[CK-TRIGGER-MATCH] 实际动作优先级输出：采样自 toRob 有效拍 trigger 字段"
                "与异常位 3 快照。"
            ),
        ),
        CoverPointDef(
            "trigger_action_priority",
            _bins(
                "action1_overrides_action0",
                "action0_bp_exp_raises",
                "action0_without_bp_exp_none",
                "multiple_groups_concurrent",
            ),
            description=(
                "[CK-TRIGGER-MATCH] 多组同时命中/优先级观察：采样自各组配置、命中向量"
                "观察与最终 trigger/breakPoint 快照。"
            ),
        ),
        CoverPointDef(
            "trigger_chain_result",
            _bins(
                "chain_off_fires",
                "chain_prev_hit_fires",
                "chain_prev_miss_blocks",
            ),
            description=(
                "[CK-TRIGGER-MATCH] chain 门控实际观察：采样自 chain 配置、前序组命中"
                "观察与最终 trigger 快照。"
            ),
        ),
        CoverPointDef(
            "trigger_bp_route",
            _bins("breakpoint_skip_cache", "no_breakpoint_normal_cache"),
            description=(
                "[CK-TRIGGER-MATCH] 断点动作决定的完成路径：采样自是否出现 dcache 请求与"
                "toRob trigger/breakPoint 快照。"
            ),
        ),
        CoverPointDef(
            "trigger_match_group",
            _int_bins({"group0": 0, "group1": 1, "group2": 2, "group3": 3}),
            description=(
                "[CK-TRIGGER-MATCH] 实际贡献动作的触发组编号：采样自配置与匹配观察快照。"
            ),
        ),
    ),
    (
        CrossDef(
            "trigger_op_class_x_hit_branch",
            ("trigger_op_class", "trigger_hit_branch"),
            include=(
                ("sc", "store_hit_only"),
                ("amo", "store_hit_only"), ("amocas", "store_hit_only"),
                ("lr", "load_hit_only"),
                ("amo", "load_hit_only"), ("amocas", "load_hit_only"),
                ("amo", "both_hit"), ("amocas", "both_hit"),
                ("lr", "no_hit"), ("sc", "no_hit"),
                ("amo", "no_hit"), ("amocas", "no_hit"),
            ),
            description=(
                "[CK-TRIGGER-MATCH] 操作类别 × store/load 命中分支交叉：采样自实际匹配快照。"
            ),
        ),
        CrossDef(
            "trigger_cfg_match_type_x_boundary",
            ("trigger_cfg_match_type", "trigger_cmp_boundary"),
            description=(
                "[CK-TRIGGER-MATCH] matchType × 地址比较边界交叉：采样自配置与 fullva/"
                "tdata2 快照。"
            ),
        ),
    ),
    goal=100.0,
    description=(
        "FG-TRIGGER (FC-TRIGGER-CFG, FC-TRIGGER-MATCH). 观察 io_csrCtrl.memTrigger 配置输入、"
        "响应拍 fullva、实际 toRob trigger/breakPoint 与是否跳过 dcache 请求的快照。"
    ),
)

# ---------------------------------------------------------------------------
# FG-CACHE: dcache request/response and LR/SC behavior
# ---------------------------------------------------------------------------

FG_CACHE = CoverGroupDef(
    "FG-CACHE",
    (
        CoverPointDef(
            "cache_req_cmd",
            _bins(
                "xlr", "xsc", "xa_swap", "xa_add", "xa_xor", "xa_and", "xa_or",
                "xa_min", "xa_max", "xa_minu", "xa_maxu",
                "xa_cas_b", "xa_cas_h", "xa_cas_w", "xa_cas_d", "xa_cas_q",
            ),
            description=(
                "[CK-CACHE-REQ] 实际 io_dcache_req.cmd 命令：采样自请求握手/有效拍快照的 "
                "cmd 字段与操作解码。"
            ),
        ),
        CoverPointDef(
            "cache_req_op_family",
            _bins("lr", "sc", "amo", "amocas_narrow", "amocas_q"),
            description=(
                "[CK-CACHE-REQ] 发起缓存请求的操作类别：采样自当前事务 fuOpType 分类。"
            ),
        ),
        CoverPointDef(
            "cache_req_size",
            _bins("b", "h", "w", "d", "q"),
            description=(
                "[CK-CACHE-REQ] 发起缓存请求的操作宽度：采样自当前事务 fuOpType 尺寸编码。"
            ),
        ),
        CoverPointDef(
            "cache_req_mask",
            _int_bins(
                {
                    "b_lane0": 1, "b_lane1": 2, "b_lane2": 4, "b_lane3": 8,
                    "b_lane4": 16, "b_lane5": 32, "b_lane6": 64, "b_lane7": 128,
                    "h_lane0": 3, "h_lane2": 12, "h_lane4": 48, "h_lane6": 192,
                    "w_lane0": 15, "w_lane4": 240,
                    "d_mask": 255, "q_mask": 65535,
                }
            ),
            description=(
                "[CK-CACHE-REQ] 实际 amo_mask 取值（按对齐地址低位与尺寸）：采样自请求"
                "握手拍 amo_mask 字段快照。"
            ),
        ),
        CoverPointDef(
            "cache_req_word_idx",
            _int_bins({str(i): i for i in range(8)}),
            description=(
                "[CK-CACHE-REQ] 实际 word_idx=paddr[5:3] 取值：采样自请求握手拍 word_idx "
                "字段快照。"
            ),
        ),
        CoverPointDef(
            "cache_req_gate",
            _bins(
                "lr_blocked",
                "lr_released",
                "nonlr_wait_std",
                "nonlr_after_data_valid",
            ),
            description=(
                "[CK-CACHE-REQ] 实际 block_lr/data_valid 门控观察：采样自 block_lr 电平、"
                "std 到达拍与 io_dcache_req.valid 首现拍快照。"
            ),
        ),
        CoverPointDef(
            "cache_req_backpressure",
            _bins("none", "one_cycle", "multi_cycle"),
            description=(
                "[CK-CACHE-REQ] 请求 ready 背压实际拍数：采样自 io_dcache_req.valid&&ready "
                "握手前等待拍号快照。"
            ),
        ),
        CoverPointDef(
            "cache_resp_branch",
            _bins("direct_nonmiss", "miss_replay", "miss_wait", "miss_replay_and_wait"),
            description=(
                "[CK-CACHE-RESP] dcache 响应分支实际路径：采样自 io_dcache_resp 有效拍"
                "序列与请求重发/等待观察快照。"
            ),
        ),
        CoverPointDef(
            "cache_resp_op_family",
            _bins("lr", "sc", "amo", "amocas_narrow", "amocas_q"),
            description=(
                "[CK-CACHE-RESP] 接收缓存响应的操作类别：采样自当前事务 fuOpType 分类。"
            ),
        ),
        CoverPointDef(
            "cache_resp_size",
            _bins("b", "h", "w", "d", "q"),
            description=(
                "[CK-CACHE-RESP] 接收缓存响应的操作宽度：采样自当前事务 fuOpType 尺寸编码。"
            ),
        ),
        CoverPointDef(
            "cache_resp_lane",
            _int_bins({str(i): i for i in range(8)}),
            description=(
                "[CK-CACHE-RESP] 响应数据选择使用的 paddr[2:0] 实际值：采样自当前事务"
                "翻译地址低位快照。"
            ),
        ),
        CoverPointDef(
            "cache_resp_sign",
            _bins("positive", "negative"),
            description=(
                "[CK-CACHE-RESP] 非 SC B/H/W/D 返回切片符号位实际值：采样自响应数据与"
                "地址/尺寸切片快照。"
            ),
        ),
        CoverPointDef(
            "cache_resp_data_source",
            _bins("sc_full_low64", "nonsc_shift_ext", "q_full_128"),
            description=(
                "[CK-CACHE-RESP] 返回数据选择实际来源：采样自当前事务类别与 toIntRf.data "
                "写回快照（SC 取完整响应低64、非SC移位扩展、Q 取128位）。"
            ),
        ),
        CoverPointDef(
            "cache_resp_q_high",
            _bins("high64_zero", "high64_nonzero"),
            description=(
                "[CK-CACHE-RESP] Q 尺寸返回数据高 64 位实际分布：采样自响应数据与 AMOCAS.Q "
                "第二次 toIntRf 写回快照。"
            ),
        ),
        CoverPointDef(
            "cache_resp_completion",
            _bins("finish_exactly_once", "miss_hold_no_premature_writeback"),
            description=(
                "[CK-CACHE-RESP] 响应完成义务观察：采样自 miss 等待期与最终非 miss 后 "
                "toRob/toIntRf 实际脉冲计数快照。"
            ),
        ),
        CoverPointDef(
            "lrsc_op",
            _bins("lr", "sc"),
            description=(
                "[CK-LRSC] 实际 LR/SC 操作类别：采样自当前事务 fuOpType 分类。"
            ),
        ),
        CoverPointDef(
            "lrsc_size",
            _bins("b", "h", "w", "d", "q"),
            description=(
                "[CK-LRSC] 实际 LR/SC 操作宽度：采样自当前事务 fuOpType 尺寸编码。"
            ),
        ),
        CoverPointDef(
            "lrsc_block_lr",
            _bins("lr_blocked_then_released", "lr_unblocked", "sc_block_lr_ignored"),
            description=(
                "[CK-LRSC] block_lr 对 LR/SC 请求的实际门控观察：采样自 block_lr 电平"
                "变化拍与 dcache 请求首现拍快照。"
            ),
        ),
        CoverPointDef(
            "lrsc_data_path",
            _bins("lr_shift_ext", "sc_low64", "sc_id0_zero", "sc_id0_one"),
            description=(
                "[CK-LRSC] LR/SC 返回数据路径与响应 id[0] 实际观察：采样自响应数据/id "
                "与 toIntRf 写回快照。"
            ),
        ),
    ),
    (
        CrossDef(
            "cache_req_op_size",
            ("cache_req_op_family", "cache_req_size"),
            include=(
                ("lr", "b"), ("lr", "h"), ("lr", "w"), ("lr", "d"), ("lr", "q"),
                ("sc", "b"), ("sc", "h"), ("sc", "w"), ("sc", "d"), ("sc", "q"),
                ("amo", "b"), ("amo", "h"), ("amo", "w"), ("amo", "d"), ("amo", "q"),
                ("amocas_narrow", "b"), ("amocas_narrow", "h"),
                ("amocas_narrow", "w"), ("amocas_narrow", "d"),
                ("amocas_q", "q"),
            ),
            description=(
                "[CK-CACHE-REQ] 请求操作类别 × 尺寸交叉：采样自实际请求握手快照。"
            ),
        ),
        CrossDef(
            "cache_resp_op_size",
            ("cache_resp_op_family", "cache_resp_size"),
            include=(
                ("lr", "b"), ("lr", "h"), ("lr", "w"), ("lr", "d"), ("lr", "q"),
                ("sc", "b"), ("sc", "h"), ("sc", "w"), ("sc", "d"), ("sc", "q"),
                ("amo", "b"), ("amo", "h"), ("amo", "w"), ("amo", "d"), ("amo", "q"),
                ("amocas_narrow", "b"), ("amocas_narrow", "h"),
                ("amocas_narrow", "w"), ("amocas_narrow", "d"),
                ("amocas_q", "q"),
            ),
            description=(
                "[CK-CACHE-RESP] 响应操作类别 × 尺寸交叉：采样自实际响应与写回快照。"
            ),
        ),
        CrossDef(
            "cache_resp_size_x_lane",
            ("cache_resp_size", "cache_resp_lane"),
            include=(
                ("b", "0"), ("b", "1"), ("b", "2"), ("b", "3"),
                ("b", "4"), ("b", "5"), ("b", "6"), ("b", "7"),
                ("h", "0"), ("h", "2"), ("h", "4"), ("h", "6"),
                ("w", "0"), ("w", "4"),
                ("d", "0"), ("q", "0"),
            ),
            description=(
                "[CK-CACHE-RESP] 响应尺寸 × 字节通道交叉：采样自实际地址低位与响应数据快照。"
            ),
        ),
        CrossDef(
            "lrsc_op_x_size",
            ("lrsc_op", "lrsc_size"),
            description=(
                "[CK-LRSC] LR/SC 操作类别 × 尺寸交叉：采样自实际请求/响应快照。"
            ),
        ),
        CrossDef(
            "lrsc_op_x_data_path",
            ("lrsc_op", "lrsc_data_path"),
            include=(
                ("lr", "lr_shift_ext"),
                ("sc", "sc_low64"), ("sc", "sc_id0_zero"), ("sc", "sc_id0_one"),
            ),
            description=(
                "[CK-LRSC] LR/SC 数据路径交叉：采样自响应数据/id 与写回快照。"
            ),
        ),
    ),
    goal=100.0,
    description=(
        "FG-CACHE (FC-CACHE-REQ, FC-CACHE-RESP, FC-LRSC). 观察 io_dcache_req 全部导出字段、"
        "io_dcache_block_lr、io_dcache_resp 与 toIntRf/toRob 写回快照。"
    ),
)

# ---------------------------------------------------------------------------
# FG-WB: writeback, multi-uop completion, feedback
# ---------------------------------------------------------------------------

FG_WB = CoverGroupDef(
    "FG-WB",
    (
        CoverPointDef(
            "rob_wb_count",
            _bins("normal_once", "amocas_narrow_twice", "amocas_q_four"),
            description=(
                "[CK-WB-ROB] 每笔事务实际 io_out_toRob.valid 脉冲计数分类：采样自逐拍 "
                "toRob.valid 快照计数。"
            ),
        ),
        CoverPointDef(
            "rob_wb_path",
            _bins("normal_cache_finish", "exception_skip_finish", "breakpoint_skip_finish"),
            description=(
                "[CK-WB-ROB] 实际完成路径：采样自是否出现 dcache 请求、异常位与 trigger "
                "的写回快照。"
            ),
        ),
        CoverPointDef(
            "rob_wb_fields_mask",
            {"all_fields_match": Bin.values(15)},
            description=(
                "[CK-WB-ROB] toRob 导出字段逐拍比较位图（bit0 robIdx、bit1 异常稀疏位、"
                "bit2 trigger、bit3 isMMIO 与来源一致）：采样自实际比较事件结果。"
            ),
        ),
        CoverPointDef(
            "rob_wb_trigger",
            _bins("none_0xF", "action1_0x1", "actionA_0xA"),
            description=(
                "[CK-WB-ROB] 写回拍实际 trigger 字段：采样自 toRob 有效拍字段快照。"
            ),
        ),
        CoverPointDef(
            "rob_wb_is_mmio",
            _bins("not_mmio", "mmio"),
            description=(
                "[CK-WB-ROB] 写回拍实际 debugInfo_isMMIO：采样自 toRob 有效拍字段快照。"
            ),
        ),
        CoverPointDef(
            "rob_wb_idle",
            {"idle_after_last_rob_no_extra": Bin.values("idle_after_last_rob_no_extra")},
            description=(
                "[CK-WB-ROB] 最后写回后空闲观察：采样自最后 toRob 脉冲后下一拍 "
                "io_in.ready=1 且无额外 toRob/toIntRf 脉冲的端口快照。"
            ),
        ),
        CoverPointDef(
            "int_wb_count",
            _bins("normal_once", "amocas_narrow_once", "amocas_q_twice"),
            description=(
                "[CK-WB-INT] 每笔事务实际 io_out_toIntRf.valid 脉冲计数分类：采样自逐拍 "
                "toIntRf.valid 快照计数。"
            ),
        ),
        CoverPointDef(
            "int_wb_pdest",
            _bins("pdest1", "pdest2"),
            description=(
                "[CK-WB-INT] 实际 toIntRf.pdest 身份：采样自写回拍 pdest 与事务 pdest1/"
                "pdest2 的快照。"
            ),
        ),
        CoverPointDef(
            "int_wb_data_source",
            _bins("low64_s_finish", "high64_s_finish2"),
            description=(
                "[CK-WB-INT] 实际写回数据半字来源：采样自写回拍 data 与完成状态相位快照"
                "（低64来自 s_finish，高64来自 s_finish2）。"
            ),
        ),
        CoverPointDef(
            "int_wb_contract_mask",
            {"full_pdest_data_phase_match": Bin.values(7)},
            description=(
                "[CK-WB-INT] toIntRf 契约位图（bit0 pdest、bit1 data、bit2 valid 仅在 "
                "s_finish/s_finish2）：采样自实际比较事件结果。"
            ),
        ),
        CoverPointDef(
            "int_wb_extra_idle",
            _bins("extra_wb_silent", "idle_silent"),
            description=(
                "[CK-WB-INT] 非写回状态实际观察：采样自 s_extra_wb/s_extra_wb2 与空闲拍 "
                "io_out_toIntRf.valid=0 的端口快照。"
            ),
        ),
        CoverPointDef(
            "feedback_pattern",
            _bins(
                "single_pulse",
                "continuous_multi_cycle",
                "idle_then_pulse",
                "during_busy_ready0",
                "ready1_pulse",
            ),
            description=(
                "[CK-WB-FEEDBACK] 实际 io_in.valid 驱动模式：采样自逐拍 io_in.valid 与 "
                "io_in.ready 输入历史快照。"
            ),
        ),
        CoverPointDef(
            "feedback_latency",
            _bins("two_cycle_delay_match", "reset_clears_pipeline", "post_reset_rebuild"),
            description=(
                "[CK-WB-FEEDBACK] feedbackSlow.valid 与输入历史/复位的实际观察：采样自"
                "逐拍 io_feedbackSlow.valid 与 io_in.valid 延迟模型比较事件。"
            ),
        ),
        CoverPointDef(
            "feedback_ready",
            _bins("valid_while_ready0", "valid_while_ready1"),
            description=(
                "[CK-WB-FEEDBACK] feedbackSlow 延迟有效与 ready 的实际关系：采样自有效拍"
                " io_in.ready 电平快照。"
            ),
        ),
    ),
    (
        CrossDef(
            "rob_wb_count_x_path",
            ("rob_wb_count", "rob_wb_path"),
            include=(
                ("normal_once", "normal_cache_finish"),
                ("normal_once", "exception_skip_finish"),
                ("normal_once", "breakpoint_skip_finish"),
                ("amocas_narrow_twice", "normal_cache_finish"),
                ("amocas_narrow_twice", "exception_skip_finish"),
                ("amocas_q_four", "normal_cache_finish"),
                ("amocas_q_four", "exception_skip_finish"),
            ),
            description=(
                "[CK-WB-ROB] 写回次数分类 × 完成路径交叉：采样自实际 toRob 计数与路径快照。"
            ),
        ),
        CrossDef(
            "int_wb_count_x_pdest",
            ("int_wb_count", "int_wb_pdest"),
            include=(
                ("normal_once", "pdest1"),
                ("amocas_narrow_once", "pdest1"),
                ("amocas_q_twice", "pdest1"),
                ("amocas_q_twice", "pdest2"),
            ),
            description=(
                "[CK-WB-INT] 写回次数分类 × pdest 身份交叉：采样自实际 toIntRf 快照。"
            ),
        ),
        CrossDef(
            "int_wb_count_x_source",
            ("int_wb_count", "int_wb_data_source"),
            include=(
                ("normal_once", "low64_s_finish"),
                ("amocas_narrow_once", "low64_s_finish"),
                ("amocas_q_twice", "low64_s_finish"),
                ("amocas_q_twice", "high64_s_finish2"),
            ),
            description=(
                "[CK-WB-INT] 写回次数分类 × 数据半字来源交叉：采样自实际 toIntRf 快照。"
            ),
        ),
    ),
    goal=100.0,
    description=(
        "FG-WB (FC-WB-ROB, FC-WB-INT, FC-WB-FEEDBACK). 观察 io_out_toRob、io_out_toIntRf、"
        "io_out_toFpRf 端口事实与 io_feedbackSlow.valid 逐拍快照。"
    ),
)

# ---------------------------------------------------------------------------
# FG-RESET: reset control-state clearing and first transaction
# ---------------------------------------------------------------------------

FG_RESET = CoverGroupDef(
    "FG-RESET",
    (
        CoverPointDef(
            "reset_kind",
            _bins("idle", "after_exception", "after_trigger_cfg"),
            description=(
                "[CK-RESET] 施加复位的实际前态类别：采样自复位前端口/事务历史快照。"
            ),
        ),
        CoverPointDef(
            "reset_clean_signal",
            _bins(
                "in_ready_1",
                "req_valid_0",
                "to_rob_valid_0",
                "to_intrf_valid_0",
                "exinfo_valid_0",
                "feedback_valid_0",
            ),
            description=(
                "[CK-RESET] 复位期间/释放后实际观察到的干净输出信号：采样自各端口 valid/"
                "ready 快照。"
            ),
        ),
        CoverPointDef(
            "reset_cleared_state",
            _bins(
                "exception_info_cleared",
                "trigger_0xF_after_reset",
                "no_stale_exception_bits",
                "enable_vec_cleared_no_hit",
            ),
            description=(
                "[CK-RESET] 复位清除控制状态的实际观察：采样自复位前异常/触发配置与复位后"
                " exceptionInfo/toRob trigger/异常位快照。"
            ),
        ),
        CoverPointDef(
            "reset_first_txn",
            {"first_txn_accepted_completed_once": Bin.values("first_txn_accepted_completed_once")},
            description=(
                "[CK-RESET] 复位释放后首个合法事务观察：采样自首次握手接受、完成写回与"
                "无残留 valid 的端口快照。"
            ),
        ),
    ),
    (
        CrossDef(
            "reset_kind_x_clean_signal",
            ("reset_kind", "reset_clean_signal"),
            description=(
                "[CK-RESET] 复位前态类别 × 干净输出信号交叉：采样自实际复位窗口端口快照。"
            ),
        ),
        CrossDef(
            "reset_kind_x_cleared_state",
            ("reset_kind", "reset_cleared_state"),
            include=(
                ("after_exception", "exception_info_cleared"),
                ("after_exception", "no_stale_exception_bits"),
                ("after_trigger_cfg", "trigger_0xF_after_reset"),
                ("after_trigger_cfg", "enable_vec_cleared_no_hit"),
            ),
            description=(
                "[CK-RESET] 复位前态类别 × 清除状态观察交叉：采样自实际复位前后快照。"
            ),
        ),
    ),
    goal=100.0,
    description=(
        "FG-RESET (FC-RESET). 观察异步高有效 reset 期间与释放后的 io_in_ready、请求 valid、"
        "toRob/toIntRf、exceptionInfo、feedbackSlow 与首个合法事务快照。"
    ),
)

# ---------------------------------------------------------------------------
# Formal instance registry and declared sampling entries
# ---------------------------------------------------------------------------

FG_ACCEPT_GROUP = FG_ACCEPT.instantiate("AtomicsUnit.FG-ACCEPT", contract=CONTRACT)
FG_TLB_GROUP = FG_TLB.instantiate("AtomicsUnit.FG-TLB", contract=CONTRACT)
FG_PM_EXC_GROUP = FG_PM_EXC.instantiate("AtomicsUnit.FG-PM-EXC", contract=CONTRACT)
FG_TRIGGER_GROUP = FG_TRIGGER.instantiate("AtomicsUnit.FG-TRIGGER", contract=CONTRACT)
FG_CACHE_GROUP = FG_CACHE.instantiate("AtomicsUnit.FG-CACHE", contract=CONTRACT)
FG_WB_GROUP = FG_WB.instantiate("AtomicsUnit.FG-WB", contract=CONTRACT)
FG_RESET_GROUP = FG_RESET.instantiate("AtomicsUnit.FG-RESET", contract=CONTRACT)

FORMAL_GROUPS: dict[str, Any] = {
    "FG-ACCEPT": FG_ACCEPT_GROUP,
    "FG-TLB": FG_TLB_GROUP,
    "FG-PM-EXC": FG_PM_EXC_GROUP,
    "FG-TRIGGER": FG_TRIGGER_GROUP,
    "FG-CACHE": FG_CACHE_GROUP,
    "FG-WB": FG_WB_GROUP,
    "FG-RESET": FG_RESET_GROUP,
}

_POINT_NAMES: dict[str, tuple[str, ...]] = {
    "FG-ACCEPT": (
        "accept_event", "accept_op", "accept_size", "accept_latch_scope",
        "std_collection", "std_slot_count", "std_broadcast_size", "std_gate_timing",
    ),
    "FG-TLB": (
        "dtlb_req_cmd", "dtlb_req_response_filter", "dtlb_req_timing_contract",
        "tlb_align_size", "tlb_align_result", "tlb_excp_field", "tlb_excp_op",
        "tlb_excp_route", "tlb_resp_derivation", "tlb_exinfo_vs_nonleaf_pte",
        "sbuf_flush_site_mask", "sbuf_path", "sbuf_op",
    ),
    "FG-PM-EXC": (
        "pm_pbmt", "pm_pmp_mmio", "pm_pmp_ld", "pm_pmp_st", "pm_pa_fault",
        "pm_pa_op", "pm_route", "pm_is_mmio", "pm_exc_cause", "pm_trigger_latch",
        "cache_error_enable", "cache_error_resp", "cache_error_op",
        "cache_error_exc_bits", "redirect_event", "redirect_exception_kind",
    ),
    "FG-TRIGGER": (
        "trigger_cfg_group", "trigger_cfg_effect", "trigger_cfg_match_type",
        "trigger_cmp_boundary", "trigger_hit_branch", "trigger_op_class",
        "trigger_mask_condition", "trigger_action_result", "trigger_action_priority",
        "trigger_chain_result", "trigger_bp_route", "trigger_match_group",
    ),
    "FG-CACHE": (
        "cache_req_cmd", "cache_req_op_family", "cache_req_size", "cache_req_mask",
        "cache_req_word_idx", "cache_req_gate", "cache_req_backpressure",
        "cache_resp_branch", "cache_resp_op_family", "cache_resp_size",
        "cache_resp_lane", "cache_resp_sign", "cache_resp_data_source",
        "cache_resp_q_high", "cache_resp_completion", "lrsc_op", "lrsc_size",
        "lrsc_block_lr", "lrsc_data_path",
    ),
    "FG-WB": (
        "rob_wb_count", "rob_wb_path", "rob_wb_fields_mask", "rob_wb_trigger",
        "rob_wb_is_mmio", "rob_wb_idle", "int_wb_count", "int_wb_pdest",
        "int_wb_data_source", "int_wb_contract_mask", "int_wb_extra_idle",
        "feedback_pattern", "feedback_latency", "feedback_ready",
    ),
    "FG-RESET": (
        "reset_kind", "reset_clean_signal", "reset_cleared_state", "reset_first_txn",
    ),
}

GROUP_META: dict[str, dict[str, Any]] = {
    "FG-ACCEPT": {
        "definition": FG_ACCEPT,
        "instance": FG_ACCEPT_GROUP,
        "requirements": ("FC-ACCEPT-IN", "FC-ACCEPT-STD"),
        "checkpoints": ("CK-ACCEPT-IN", "CK-ACCEPT-STD"),
        "observation": (
            "io_in.valid/ready/fuOpType/src_0/robIdx/pdest 握手；io_storeDataIn_0/1 有效路；"
            "后续 io_dtlb_req、io_dcache_req 的 amo_data/amo_cmp 与 toRob/toIntRf 身份字段。"
        ),
        "sampling_entry": "sample_accept(**values)",
        "mode": "manual",
    },
    "FG-TLB": {
        "definition": FG_TLB,
        "instance": FG_TLB_GROUP,
        "requirements": ("FC-TLB-REQ", "FC-TLB-RESP", "FC-SBUF-FLUSH"),
        "checkpoints": ("CK-TLB-REQ", "CK-TLB-RESP", "CK-SBUF-FLUSH"),
        "observation": (
            "io_dtlb_req 全部有效拍字段；io_dtlb_resp 有效拍与 miss/excp_0/pbmt_0；"
            "io_flush_sbuffer.valid/empty 与 io_dcache_req.valid 首现拍；异常位与 exceptionInfo。"
        ),
        "sampling_entry": "sample_tlb(**values)",
        "mode": "manual",
    },
    "FG-PM-EXC": {
        "definition": FG_PM_EXC,
        "instance": FG_PM_EXC_GROUP,
        "requirements": ("FC-PM-CLASS", "FC-CACHE-EXC", "FC-REDIRECT"),
        "checkpoints": ("CK-PM-CLASS", "CK-CACHE-EXC", "CK-REDIRECT"),
        "observation": (
            "io_dtlb_resp.pbmt_0、io_pmpResp.{ld,st,mmio}、io_csrCtrl.cacheErrorEnable、"
            "io_dcache_resp error/tl_error、toRob 异常稀疏位/isMMIO/trigger、"
            "io_exceptionInfo.valid 与 io_redirect.valid 时序。"
        ),
        "sampling_entry": "sample_pm_exc(**values)",
        "mode": "manual",
    },
    "FG-TRIGGER": {
        "definition": FG_TRIGGER,
        "instance": FG_TRIGGER_GROUP,
        "requirements": ("FC-TRIGGER-CFG", "FC-TRIGGER-MATCH"),
        "checkpoints": ("CK-TRIGGER-CFG", "CK-TRIGGER-MATCH"),
        "observation": (
            "io_csrCtrl.memTrigger.tUpdate/tEnableVec/debugMode/triggerCanRaiseBpExp 输入拍；"
            "io_dtlb_resp.fullva；toRob trigger/异常 bit3 与是否发起 dcache 请求。"
        ),
        "sampling_entry": "sample_trigger(**values)",
        "mode": "manual",
    },
    "FG-CACHE": {
        "definition": FG_CACHE,
        "instance": FG_CACHE_GROUP,
        "requirements": ("FC-CACHE-REQ", "FC-CACHE-RESP", "FC-LRSC"),
        "checkpoints": ("CK-CACHE-REQ", "CK-CACHE-RESP", "CK-LRSC"),
        "observation": (
            "io_dcache_req.cmd/vaddr/addr/word_idx/amo_data/amo_mask/amo_cmp 与 ready 握手；"
            "io_dcache_block_lr；io_dcache_resp data/id/miss/replay/error/tl_error；"
            "toRob/toIntRf 写回快照。"
        ),
        "sampling_entry": "sample_cache(**values)",
        "mode": "manual",
    },
    "FG-WB": {
        "definition": FG_WB,
        "instance": FG_WB_GROUP,
        "requirements": ("FC-WB-ROB", "FC-WB-INT", "FC-WB-FEEDBACK"),
        "checkpoints": ("CK-WB-ROB", "CK-WB-INT", "CK-WB-FEEDBACK"),
        "observation": (
            "逐拍 io_out_toRob.valid 与字段；io_out_toIntRf.valid/pdest/data；"
            "io_out_toFpRf 端口事实；io_feedbackSlow.valid 与 io_in.valid 两拍历史。"
        ),
        "sampling_entry": "sample_wb(**values)",
        "mode": "manual",
    },
    "FG-RESET": {
        "definition": FG_RESET,
        "instance": FG_RESET_GROUP,
        "requirements": ("FC-RESET",),
        "checkpoints": ("CK-RESET",),
        "observation": (
            "异步 reset 期间/释放后的 io_in_ready、各请求/写回/exceptionInfo/feedbackSlow "
            "valid 电平和首个合法事务完成。"
        ),
        "sampling_entry": "sample_reset(**values)",
        "mode": "manual",
    },
}

# Formal checkpoint -> (group, points/crosses) association index used by the
# consistency selftest.  Every checkpoint with planned matrix units appears here.
CK_COVERAGE_INDEX: dict[str, dict[str, tuple[str, ...]]] = {
    "CK-ACCEPT-IN": {
        "group": "FG-ACCEPT",
        "points": ("accept_event", "accept_op", "accept_size", "accept_latch_scope",
                   "accept_op_x_size"),
    },
    "CK-ACCEPT-STD": {
        "group": "FG-ACCEPT",
        "points": ("std_collection", "std_slot_count", "std_broadcast_size",
                   "std_gate_timing", "std_collection_x_broadcast_size"),
    },
    "CK-TLB-REQ": {
        "group": "FG-TLB",
        "points": ("dtlb_req_cmd", "dtlb_req_response_filter",
                   "dtlb_req_timing_contract", "dtlb_req_cmd_x_filter"),
    },
    "CK-TLB-RESP": {
        "group": "FG-TLB",
        "points": ("tlb_align_size", "tlb_align_result", "tlb_excp_field",
                   "tlb_excp_op", "tlb_excp_route", "tlb_resp_derivation",
                   "tlb_exinfo_vs_nonleaf_pte", "tlb_align_size_x_result",
                   "tlb_excp_field_x_op"),
    },
    "CK-SBUF-FLUSH": {
        "group": "FG-TLB",
        "points": ("sbuf_flush_site_mask", "sbuf_path", "sbuf_op", "sbuf_path_x_op"),
    },
    "CK-PM-CLASS": {
        "group": "FG-PM-EXC",
        "points": ("pm_pbmt", "pm_pmp_mmio", "pm_pmp_ld", "pm_pmp_st",
                   "pm_pa_fault", "pm_pa_op", "pm_route", "pm_is_mmio",
                   "pm_exc_cause", "pm_trigger_latch", "pm_pbmt_x_mmio",
                   "pm_pa_fault_x_op", "pm_pbmt_x_is_mmio"),
    },
    "CK-CACHE-EXC": {
        "group": "FG-PM-EXC",
        "points": ("cache_error_enable", "cache_error_resp", "cache_error_op",
                   "cache_error_exc_bits", "cache_error_enable_x_resp_x_op",
                   "cache_error_exc_bits_x_op"),
    },
    "CK-REDIRECT": {
        "group": "FG-PM-EXC",
        "points": ("redirect_event", "redirect_exception_kind",
                   "redirect_exception_kind_x_event"),
    },
    "CK-TRIGGER-CFG": {
        "group": "FG-TRIGGER",
        "points": ("trigger_cfg_group", "trigger_cfg_effect"),
    },
    "CK-TRIGGER-MATCH": {
        "group": "FG-TRIGGER",
        "points": ("trigger_cfg_match_type", "trigger_cmp_boundary",
                   "trigger_hit_branch", "trigger_op_class",
                   "trigger_mask_condition", "trigger_action_result",
                   "trigger_action_priority", "trigger_chain_result",
                   "trigger_bp_route", "trigger_match_group",
                   "trigger_op_class_x_hit_branch",
                   "trigger_cfg_match_type_x_boundary"),
    },
    "CK-CACHE-REQ": {
        "group": "FG-CACHE",
        "points": ("cache_req_cmd", "cache_req_op_family", "cache_req_size",
                   "cache_req_mask", "cache_req_word_idx", "cache_req_gate",
                   "cache_req_backpressure", "cache_req_op_size"),
    },
    "CK-CACHE-RESP": {
        "group": "FG-CACHE",
        "points": ("cache_resp_branch", "cache_resp_op_family", "cache_resp_size",
                   "cache_resp_lane", "cache_resp_sign", "cache_resp_data_source",
                   "cache_resp_q_high", "cache_resp_completion",
                   "cache_resp_op_size", "cache_resp_size_x_lane"),
    },
    "CK-LRSC": {
        "group": "FG-CACHE",
        "points": ("lrsc_op", "lrsc_size", "lrsc_block_lr", "lrsc_data_path",
                   "lrsc_op_x_size", "lrsc_op_x_data_path"),
    },
    "CK-WB-ROB": {
        "group": "FG-WB",
        "points": ("rob_wb_count", "rob_wb_path", "rob_wb_fields_mask",
                   "rob_wb_trigger", "rob_wb_is_mmio", "rob_wb_idle",
                   "rob_wb_count_x_path"),
    },
    "CK-WB-INT": {
        "group": "FG-WB",
        "points": ("int_wb_count", "int_wb_pdest", "int_wb_data_source",
                   "int_wb_contract_mask", "int_wb_extra_idle",
                   "int_wb_count_x_pdest", "int_wb_count_x_source"),
    },
    "CK-WB-FEEDBACK": {
        "group": "FG-WB",
        "points": ("feedback_pattern", "feedback_latency", "feedback_ready"),
    },
    "CK-RESET": {
        "group": "FG-RESET",
        "points": ("reset_kind", "reset_clean_signal", "reset_cleared_state",
                   "reset_first_txn", "reset_kind_x_clean_signal",
                   "reset_kind_x_cleared_state"),
    },
}


def _sample(group_id: str, metadata: Mapping[str, Any] | None = None, **values: Any):
    """Sample one formal group; unspecified points use the unmatched sentinel."""
    if group_id not in FORMAL_GROUPS:
        raise KeyError(f"unknown formal cover group: {group_id}")
    unknown = set(values) - set(_POINT_NAMES[group_id])
    if unknown:
        raise KeyError(f"unknown coverage point(s) for {group_id}: {sorted(unknown)}")
    payload = {
        point: values.get(point, NOT_APPLICABLE)
        for point in _POINT_NAMES[group_id]
    }
    return FORMAL_GROUPS[group_id].sample(payload, metadata=metadata)


def sample_accept(metadata: Mapping[str, Any] | None = None, **values: Any):
    return _sample("FG-ACCEPT", metadata=metadata, **values)


def sample_tlb(metadata: Mapping[str, Any] | None = None, **values: Any):
    return _sample("FG-TLB", metadata=metadata, **values)


def sample_pm_exc(metadata: Mapping[str, Any] | None = None, **values: Any):
    return _sample("FG-PM-EXC", metadata=metadata, **values)


def sample_trigger(metadata: Mapping[str, Any] | None = None, **values: Any):
    return _sample("FG-TRIGGER", metadata=metadata, **values)


def sample_cache(metadata: Mapping[str, Any] | None = None, **values: Any):
    return _sample("FG-CACHE", metadata=metadata, **values)


def sample_wb(metadata: Mapping[str, Any] | None = None, **values: Any):
    return _sample("FG-WB", metadata=metadata, **values)


def sample_reset(metadata: Mapping[str, Any] | None = None, **values: Any):
    return _sample("FG-RESET", metadata=metadata, **values)


# ---------------------------------------------------------------------------
# Auxiliary selftest coverage group (isolated from formal DUT coverage)
# ---------------------------------------------------------------------------

SELFTEST_SAMPLING_DEF = CoverGroupDef(
    "AtomicsUnit.selftest.sampling",
    (
        CoverPointDef(
            "sample_api",
            _bins(
                "formal_route_accept",
                "formal_route_tlb",
                "formal_route_pm_exc",
                "formal_route_trigger",
                "formal_route_cache",
                "formal_route_wb",
                "formal_route_reset",
                "sentinel_unmatched",
                "helper_report",
            ),
            description=(
                "辅助自检采样路径与局部 report() 命中检查，capture=False，不计入正式功能覆盖。"
            ),
        ),
    ),
    goal=100.0,
    description=(
        "Auxiliary selftest group: local reporting/assertion only; excluded from formal DUT "
        "functional coverage by capture=False."
    ),
)

SELFTEST_SAMPLING = SELFTEST_SAMPLING_DEF.instantiate(
    "AtomicsUnit.selftest.sampling",
    capture=False,
    contract=CONTRACT,
)


def sample_selftest(route: str):
    """Record one isolated selftest sampling-route hit and return the local sample."""
    return SELFTEST_SAMPLING.sample({"sample_api": route})


def declared_checkpoints() -> tuple[str, ...]:
    """Return checkpoint IDs formally associated with coverage points/crosses."""
    return tuple(CK_COVERAGE_INDEX)


def formal_summary() -> dict[str, Any]:
    """Return a lightweight local summary without changing coverage counts."""
    return {
        group_id: {
            "requirements": GROUP_META[group_id]["requirements"],
            "checkpoints": GROUP_META[group_id]["checkpoints"],
            "points": _POINT_NAMES[group_id],
            "sampling_entry": GROUP_META[group_id]["sampling_entry"],
        }
        for group_id in FORMAL_GROUPS
    }
