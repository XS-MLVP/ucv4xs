"""Functional coverage model for the StoreQueue DUT.

This module declares the formal functional coverage groups and points for the
30 checkpoints (CK-*) in `ut_project/docs/spec/design/StoreQueue.md` and the
scenario outcomes in `ut_project/docs/spec/verification/StoreQueue.md`.

Design contract:
- One formal `CoverGroupDef` per behavior group `FG-*` in the design spec.
- Every formal `CoverPointDef` description starts with `[CK-...]` and states
  the counting source: legal stimulus, independent expected outcome, DUT
  observation, or comparison event.
- Formal groups use the task default goal (100%) and contain only bins that a
  compliant DUT can reach under legal stimulus. Gap/deferred/out-of-domain
  boundaries are recorded in `CHECKPOINT_GAPS` and the diagnostic groups below.
- Diagnostic/self-check groups are instantiated with `capture=False` and
  `weight=0`; they never contribute to formal functional coverage totals.

The sampling entry is `StoreQueueCoverage.sample(group_id, snapshot)`: a
transaction snapshot produced by the environment/monitor in the same consumer
path that performs comparison. No claim is made here that sampling has been
wired or hit; that is verified in later environment/test stages.
"""

from __future__ import annotations

from typing import Any, Mapping

from toffee import Bin, CoverGroupDef, CoverPointDef, CrossDef


GOAL = 100.0
SAMPLING_ENTRY = "StoreQueueCoverage.sample"

# ---------------------------------------------------------------------------
# Traceability: checkpoint -> requirement -> behavior group (from design spec)
# ---------------------------------------------------------------------------

CHECKPOINT_REQUIREMENTS: dict[str, dict[str, str]] = {
    "CK-CLK-RESET": {"requirement": "FC-CLK-RESET", "group": "FG-CLK-RESET"},
    "CK-LEGAL-DOMAIN": {"requirement": "FC-LEGAL-DOMAIN", "group": "FG-CLK-RESET"},
    "CK-DISPATCH-LANES": {"requirement": "FC-DISPATCH-LANES", "group": "FG-DISPATCH"},
    "CK-DISPATCH-MULTIFLOW": {"requirement": "FC-DISPATCH-MULTIFLOW", "group": "FG-DISPATCH"},
    "CK-PERMIT-COMMIT": {"requirement": "FC-PERMIT-COMMIT", "group": "FG-PERMIT"},
    "CK-PERMIT-SPECIAL": {"requirement": "FC-PERMIT-SPECIAL", "group": "FG-PERMIT"},
    "CK-RETIRE-EMPTY": {"requirement": "FC-RETIRE-EMPTY", "group": "FG-RETIRE"},
    "CK-RETIRE-ONCE": {"requirement": "FC-RETIRE-ONCE", "group": "FG-RETIRE"},
    "CK-CREDIT-PREFIX": {"requirement": "FC-CREDIT-PREFIX", "group": "FG-CREDIT"},
    "CK-CREDIT-MULTI": {"requirement": "FC-CREDIT-MULTI", "group": "FG-CREDIT"},
    "CK-READY-STA": {"requirement": "FC-READY-STA", "group": "FG-READY"},
    "CK-READY-VEC": {"requirement": "FC-READY-VEC", "group": "FG-READY"},
    "CK-WRITE-SBUF": {"requirement": "FC-WRITE-SBUF", "group": "FG-WRITE"},
    "CK-WRITE-SPLIT": {"requirement": "FC-WRITE-SPLIT", "group": "FG-WRITE"},
    "CK-WRITE-UQ": {"requirement": "FC-WRITE-UQ", "group": "FG-WRITE"},
    "CK-FWD-PIPE": {"requirement": "FC-FWD-PIPE", "group": "FG-FORWARD"},
    "CK-FWD-MATCH": {"requirement": "FC-FWD-MATCH", "group": "FG-FORWARD"},
    "CK-FWD-OUT": {"requirement": "FC-FWD-OUT", "group": "FG-FORWARD"},
    "CK-SPECIAL-NC": {"requirement": "FC-SPECIAL-NC", "group": "FG-SPECIAL"},
    "CK-SPECIAL-CBO": {"requirement": "FC-SPECIAL-CBO", "group": "FG-SPECIAL"},
    "CK-SPECIAL-EXC": {"requirement": "FC-SPECIAL-EXC", "group": "FG-SPECIAL"},
    "CK-SPECIAL-WB": {"requirement": "FC-SPECIAL-WB", "group": "FG-SPECIAL"},
    "CK-ZERO-SEQ": {"requirement": "FC-ZERO-SEQ", "group": "FG-ZERO"},
    "CK-RECOVER-PROTO": {"requirement": "FC-RECOVER-PROTO", "group": "FG-RECOVER"},
    "CK-RECOVER-REUSE": {"requirement": "FC-RECOVER-REUSE", "group": "FG-RECOVER"},
    "CK-RECOVER-UQ": {"requirement": "FC-RECOVER-UQ", "group": "FG-RECOVER"},
    "CK-CAP-FULL": {"requirement": "FC-CAP-FULL", "group": "FG-CAPACITY"},
    "CK-CAP-DRAIN": {"requirement": "FC-CAP-DRAIN", "group": "FG-CAPACITY"},
    "CK-CONCURRENT": {"requirement": "FC-CONCURRENT", "group": "FG-CONCURRENT"},
    "CK-FAULT": {"requirement": "FC-FAULT", "group": "FG-CONCURRENT"},
}

# Documented gaps / deferred / out-of-domain boundaries (not formal bins).
CHECKPOINT_GAPS: dict[str, str] = {
    "CK-CLK-RESET": "外部在途账本同步与最短复位宽度合同缺失（M-RESET-EXT-SYNC out-of-domain）",
    "CK-LEGAL-DOMAIN": "独立 producer/backend/ROB/StoreUnit 合法域合同与参数缺失（M-LEGAL-CONTRACT-GAP gap）",
    "CK-DISPATCH-LANES": "内部快照逐字段与 allowEnqueue/redirect 当拍门控不可直接观察（M-DISPATCH-SNAPSHOT-GAP, M-DISPATCH-GATE-GAP gap）",
    "CK-DISPATCH-MULTIFLOW": "numLsElem 上限与 SQ Multiple/SnapshotInterval 参数缺失（M-MULTIFLOW-BOUND-GAP gap）",
    "CK-PERMIT-COMMIT": "commitPtr 每拍 4 项内部宽度未导出（M-PERMIT-WIDTH-GAP gap）",
    "CK-RETIRE-EMPTY": "下游真实存储可见性由上层承接（M-RETIRE-EMPTY-VISIBILITY out-of-domain）",
    "CK-CREDIT-PREFIX": "vecInactive 固定接 0 且无顶层端口（M-CREDIT-VECINACTIVE-GAP gap）",
    "CK-FWD-PIPE": "无 s1Resp 端口，只能以 s2Resp 至多一次有效响应佐证（M-FWD-PIPE-NOS1RESP-GAP gap）",
    "CK-SPECIAL-NC": "Uncache idResp mid/nc 与 resp corrupt/denied 字段未导出（M-SPECIAL-NC-ERR-GAP gap）",
    "CK-SPECIAL-CBO": "CBO TLB miss 缺独立合同（M-CBO-TLBMISS-GAP gap）",
    "CK-SPECIAL-EXC": "gpaddr/向量元数据/vaNeedExt/uopIdx/vl/vstart 未导出（M-EXC-GAP-FIELDS gap）",
    "CK-SPECIAL-WB": "ForceWriteUpper/Lower 参数缺失，forceWrite 精确阈值 open（M-WB-FORCEWRITE-GAP gap）",
    "CK-RECOVER-PROTO": "level/isFormer 精确取消边界、恢复拍数及 redirect 当拍不入队合同缺失（M-RECOVER-LEVEL-GAP, M-RECOVER-TIMING-GAP, M-RECOVER-NOENQ-GAP gap）",
    "CK-RECOVER-REUSE": "合法重发新 UID 规则与新旧 owner 绑定合同缺失（M-RECOVER-REISSUE-GAP gap）",
    "CK-CAP-FULL": "63/64/127/128 精确 full 阈值、SqPtr flags 语义与参数缺失（M-CAP-THRESHOLD-GAP gap）；full_asserted_observed 因 basis=open/精确阈值未确认且合法 64 槽窗口下当前 RTL 不可达，保留为 DIAG-CAPACITY-OPEN 诊断记录（不参与正式目标）",
    "CK-CAP-DRAIN": "forceWrite 阈值、有界完成上界与公平性合同缺失（M-CAP-DRAIN-FORCE-GAP, M-CAP-DRAIN-BOUND-GAP gap）",
    "CK-CONCURRENT": "合法混合并发全空间穷举与公平性合同缺失，采用固定种子分层抽样（M-CONCURRENT-SPACE-GAP gap）",
    "CK-FAULT": "源码 XSError/assert 可达性与非法探针出域（M-FAULT-ILLEGAL-PROBE out-of-domain, M-FAULT-UNREACHABLE-GAP gap）",
    "CK-WRITE-SPLIT": "UQ 释放后第二页整核可见性由上层承接（M-WRITE-SPLIT-VISIBILITY out-of-domain）",
}


# ---------------------------------------------------------------------------
# Formal coverage groups (one per FG in the design spec)
# ---------------------------------------------------------------------------

FG_CLK_RESET = CoverGroupDef(
    "FG-CLK-RESET",
    (
        CoverPointDef(
            "reset_context",
            {
                "empty_reset": Bin.values("empty_reset"),
                "active_reset": Bin.values("active_reset"),
                "wait_resp_reset": Bin.values("wait_resp_reset"),
                "writeback_reset": Bin.values("writeback_reset"),
            },
            goal=GOAL,
            description="[CK-CLK-RESET] 复位施加前态类别（计数来源：实际激励快照）",
        ),
        CoverPointDef(
            "reset_outcome",
            {
                "ctrl_idle": Bin.values("ctrl_idle"),
                "no_stale_output": Bin.values("no_stale_output"),
                "new_uid_once": Bin.values("new_uid_once"),
                "drained_empty": Bin.values("drained_empty"),
            },
            goal=GOAL,
            description="[CK-CLK-RESET] 复位后控制输出初态、旧 UID 无输出、新 UID 完成一次（计数来源：DUT 实测+比较事件）",
        ),
        CoverPointDef(
            "legal_domain_outcome",
            {
                "settled_once": Bin.values("settled_once"),
                "outstanding_zero": Bin.values("outstanding_zero"),
            },
            goal=GOAL,
            description="[CK-LEGAL-DOMAIN] 合法历史下已接受 UID 结清且无未结清项（计数来源：独立预期+DUT 实测）",
        ),
    ),
    goal=GOAL,
    description="FG-CLK-RESET：时钟/复位与合法输入域（FC-CLK-RESET, FC-LEGAL-DOMAIN）；观察 reset 前态、控制输出与 UID 账本",
)

FG_DISPATCH = CoverGroupDef(
    "FG-DISPATCH",
    (
        CoverPointDef(
            "lane_pattern",
            {
                "single_lane": Bin.values("single_lane"),
                "sparse_multi_lane": Bin.values("sparse_multi_lane"),
                "all_lanes": Bin.values("all_lanes"),
                "filtered_mixed": Bin.values("filtered_mixed"),
            },
            goal=GOAL,
            description="[CK-DISPATCH-LANES] 8 lane valid/needAlloc 稀疏组合（计数来源：实际激励 io_enq_req_0..7）",
        ),
        CoverPointDef(
            "lane_order",
            {
                "compressed_in_lane_order": Bin.values("compressed_in_lane_order"),
                "filtered_no_side_effect": Bin.values("filtered_no_side_effect"),
            },
            goal=GOAL,
            description="[CK-DISPATCH-LANES] 仅 valid&needAlloc lane 按 lane 顺序压缩且被过滤 lane 无副作用（计数来源：独立预期+DUT 实测）",
        ),
        CoverPointDef(
            "multiflow_count",
            {
                "zero_flow": Bin.values("zero_flow"),
                "single_flow": Bin.values("single_flow"),
                "multi_flow": Bin.values("multi_flow"),
            },
            goal=GOAL,
            description="[CK-DISPATCH-MULTIFLOW] numLsElem 0/1/多 flow 类别（计数来源：实际激励 io_enq_req_*_uop_numLsElem）",
        ),
        CoverPointDef(
            "multiflow_retire",
            {
                "last_flow_retires_once": Bin.values("last_flow_retires_once"),
                "early_flow_no_retire": Bin.values("early_flow_no_retire"),
                "next_uop_starts_after_retire": Bin.values("next_uop_starts_after_retire"),
            },
            goal=GOAL,
            description="[CK-DISPATCH-MULTIFLOW] 仅最后 flow 真实释放后虚拟 uop 退休一次并启动后续 uop（计数来源：DUT 实测+比较事件）",
        ),
    ),
    goal=GOAL,
    description="FG-DISPATCH：8 lane dispatch 过滤/压缩与多 flow 分配退休（FC-DISPATCH-LANES, FC-DISPATCH-MULTIFLOW）",
)

FG_PERMIT = CoverGroupDef(
    "FG-PERMIT",
    (
        CoverPointDef(
            "permit_boundary",
            {
                "no_permit_no_write": Bin.values("no_permit_no_write"),
                "permit_prefix_writes": Bin.values("permit_prefix_writes"),
            },
            goal=GOAL,
            description="[CK-PERMIT-COMMIT] 未许可无写/无释放，许可后前缀按序提交（计数来源：独立许可账本+DUT 实测）",
        ),
        CoverPointDef(
            "permit_commit_outcome",
            {
                "ordered_once": Bin.values("ordered_once"),
                "no_early_release": Bin.values("no_early_release"),
            },
            goal=GOAL,
            description="[CK-PERMIT-COMMIT] 获许可条目按序各完成一次且无提前释放（计数来源：比较事件）",
        ),
        CoverPointDef(
            "special_permit_order",
            {
                "ordinary_writes_under_permit": Bin.values("ordinary_writes_under_permit"),
                "special_waits_head_permit": Bin.values("special_waits_head_permit"),
                "special_wb_after_response": Bin.values("special_wb_after_response"),
            },
            goal=GOAL,
            description="[CK-PERMIT-SPECIAL] 普通项按许可写，特殊项等待 ROB head 许可与响应后写回（计数来源：独立预期+DUT 实测）",
        ),
        CoverPointDef(
            "special_complete",
            {
                "mixed_complete_once": Bin.values("mixed_complete_once"),
            },
            goal=GOAL,
            description="[CK-PERMIT-SPECIAL] 普通与特殊混合项各按许可完成一次无抢占遗留（计数来源：比较事件）",
        ),
    ),
    goal=GOAL,
    description="FG-PERMIT：ROB head preCommit/retired 许可与普通/特殊提交边界（FC-PERMIT-COMMIT, FC-PERMIT-SPECIAL）",
)

FG_RETIRE = CoverGroupDef(
    "FG-RETIRE",
    (
        CoverPointDef(
            "retire_empty_state",
            {
                "vsq_retired_psq_pending": Bin.values("vsq_retired_psq_pending"),
                "payload_held_until_fire": Bin.values("payload_held_until_fire"),
                "empty_after_all_fire": Bin.values("empty_after_all_fire"),
            },
            goal=GOAL,
            description="[CK-RETIRE-EMPTY] VSQ 已退休/PSQ 未 fire 中间态 sqEmpty=false、fire 前载荷保持、结清后 empty=true（计数来源：DUT 实测 io_sqEmpty/writeToSbuffer）",
        ),
        CoverPointDef(
            "retire_empty_transition",
            {
                "empty_false_to_true": Bin.values("empty_false_to_true"),
                "empty_stays_false_under_backpressure": Bin.values("empty_stays_false_under_backpressure"),
            },
            goal=GOAL,
            description="[CK-RETIRE-EMPTY] 真实 fire 前后 empty/指针相位变化（计数来源：DUT 实测+比较事件）",
        ),
        CoverPointDef(
            "completion_events",
            {
                "ordinary_sbuf_fire": Bin.values("ordinary_sbuf_fire"),
                "cross16_tail_fire": Bin.values("cross16_tail_fire"),
                "nc_idresp_finish": Bin.values("nc_idresp_finish"),
                "mmio_wb_fire": Bin.values("mmio_wb_fire"),
                "cbo_wb_fire": Bin.values("cbo_wb_fire"),
                "zero_wb_fire": Bin.values("zero_wb_fire"),
            },
            goal=GOAL,
            description="[CK-RETIRE-ONCE] 各事务流真实完成握手事件（计数来源：DUT 实测下游 handshake）",
        ),
        CoverPointDef(
            "completion_balance",
            {
                "no_extra_after_window": Bin.values("no_extra_after_window"),
                "cancelled_zero_completion": Bin.values("cancelled_zero_completion"),
            },
            goal=GOAL,
            description="[CK-RETIRE-ONCE] 每 UID 恰好一次、取消项零完成、窗口后无额外输出（计数来源：比较事件 UID 账本）",
        ),
    ),
    goal=GOAL,
    description="FG-RETIRE：退休/empty 生命周期与每 UID 恰好完成一次（FC-RETIRE-EMPTY, FC-RETIRE-ONCE）",
)

FG_CREDIT = CoverGroupDef(
    "FG-CREDIT",
    (
        CoverPointDef(
            "credit_source",
            {
                "ordinary_single_credit": Bin.values("ordinary_single_credit"),
                "cross16_tail_credit": Bin.values("cross16_tail_credit"),
                "special_no_credit": Bin.values("special_no_credit"),
            },
            goal=GOAL,
            description="[CK-CREDIT-PREFIX] 普通 store 单 credit/跨16B 尾段单 credit/特殊项不消耗（计数来源：DUT 实测+独立预期）",
        ),
        CoverPointDef(
            "credit_phase",
            {
                "t_plus_1_available": Bin.values("t_plus_1_available"),
                "prefix_deq_only": Bin.values("prefix_deq_only"),
                "special_order_blocked": Bin.values("special_order_blocked"),
            },
            goal=GOAL,
            description="[CK-CREDIT-PREFIX] T 拍 fire 的 credit 在 T+1 可用、仅连续前缀出队、旧普通背压阻断年轻特殊完成（计数来源：DUT 实测 writeToSbuffer/sqDeq）",
        ),
        CoverPointDef(
            "credit_safety",
            {
                "no_deficit": Bin.values("no_deficit"),
                "no_overflow": Bin.values("no_overflow"),
            },
            goal=GOAL,
            description="[CK-CREDIT-PREFIX] 信用余额无欠账/无溢出（计数来源：比较事件独立信用账本）",
        ),
        CoverPointDef(
            "multi_flow_feedback",
            {
                "early_flow_no_vsq_release": Bin.values("early_flow_no_vsq_release"),
                "last_flow_vsq_retire": Bin.values("last_flow_vsq_retire"),
                "next_uop_after_retire": Bin.values("next_uop_after_retire"),
            },
            goal=GOAL,
            description="[CK-CREDIT-MULTI] 前序 flow 不提前释放虚拟项、最后 flow 退休一次、后续 uop 启动（计数来源：DUT 实测 sqDeq+独立预期）",
        ),
    ),
    goal=GOAL,
    description="FG-CREDIT：Sbuffer credit 语义、连续前缀出队与多 flow 释放反馈（FC-CREDIT-PREFIX, FC-CREDIT-MULTI）",
)

FG_READY = CoverGroupDef(
    "FG-READY",
    (
        CoverPointDef(
            "sta_outcome",
            {
                "addr_valid_set": Bin.values("addr_valid_set"),
                "tlb_miss_no_addr_valid": Bin.values("tlb_miss_no_addr_valid"),
                "last_request_zero_no_addr_valid": Bin.values("last_request_zero_no_addr_valid"),
            },
            goal=GOAL,
            description="[CK-READY-STA] 仅 isLastRequest&&!tlbMiss 置 addrValid（计数来源：DUT 实测 ready 位图/指针）",
        ),
        CoverPointDef(
            "sta_write",
            {
                "std_data_written": Bin.values("std_data_written"),
                "re_attr_paired": Bin.values("re_attr_paired"),
                "cbo_zero_all_zero": Bin.values("cbo_zero_all_zero"),
            },
            goal=GOAL,
            description="[CK-READY-STA] STD 数据写入、storeAddrInRe 前拍配对与 CBO.zero 全零写（计数来源：DUT 实测 writeToSbuffer 数据）",
        ),
        CoverPointDef(
            "sta_attr",
            {
                "cross16_attr": Bin.values("cross16_attr"),
                "is_cbo_attr": Bin.values("is_cbo_attr"),
                "retry_same_slot": Bin.values("retry_same_slot"),
            },
            goal=GOAL,
            description="[CK-READY-STA] cross16Byte/isCbo 属性与同槽重试（计数来源：实际激励 STA/Re + DUT 实测后续行为）",
        ),
        CoverPointDef(
            "ready_hole",
            {
                "hole_blocks_prefix": Bin.values("hole_blocks_prefix"),
                "fill_hole_advances": Bin.values("fill_hole_advances"),
                "wrap_physical_window": Bin.values("wrap_physical_window"),
            },
            goal=GOAL,
            description="[CK-READY-VEC] ready 前缀洞阻断、补洞推进与跨物理窗口回绕（计数来源：DUT 实测 stAddr/DataReadySqPtr）",
        ),
        CoverPointDef(
            "ready_bitmap_phase",
            {
                "bitmap_one_cycle_phase": Bin.values("bitmap_one_cycle_phase"),
            },
            goal=GOAL,
            description="[CK-READY-VEC] 64 位 ready 位图按 GatedValidRegNext 一拍相位反映逐槽状态（计数来源：DUT 实测 ready vec）",
        ),
        CoverPointDef(
            "ready_ptr_bounds",
            {
                "not_above_upper": Bin.values("not_above_upper"),
                "not_below_deq": Bin.values("not_below_deq"),
            },
            goal=GOAL,
            description="[CK-READY-VEC] ready 指针不越过 physicalUpper/enqPtr 且不低于 deqPtr（计数来源：比较事件独立账本）",
        ),
    ),
    goal=GOAL,
    description="FG-READY：STA/STD 顺序、洞/重试与 LoadQueue ready 指针/位图（FC-READY-STA, FC-READY-VEC）",
)

FG_WRITE = CoverGroupDef(
    "FG-WRITE",
    (
        CoverPointDef(
            "sbuf_req_fire",
            {
                "port0_fire": Bin.values("port0_fire"),
                "port1_fire": Bin.values("port1_fire"),
                "two_port_ordered": Bin.values("two_port_ordered"),
            },
            goal=GOAL,
            description="[CK-WRITE-SBUF] writeToSbuffer 端口 fire 与端口 1 不先于端口 0（计数来源：DUT 实测 valid&ready 上升沿）",
        ),
        CoverPointDef(
            "sbuf_backpressure",
            {
                "stable_payload_under_backpressure": Bin.values("stable_payload_under_backpressure"),
                "no_loss_no_dup": Bin.values("no_loss_no_dup"),
            },
            goal=GOAL,
            description="[CK-WRITE-SBUF] 背压期间 valid/payload 稳定且不丢失不重复（计数来源：DUT 实测+比较事件）",
        ),
        CoverPointDef(
            "sbuf_release",
            {
                "fire_advances_deq_credit": Bin.values("fire_advances_deq_credit"),
            },
            goal=GOAL,
            description="[CK-WRITE-SBUF] 仅真实 fire 推进 deq/credit 并释放一次（计数来源：DUT 实测 sqDeqPtr/sqDeq）",
        ),
        CoverPointDef(
            "split_case",
            {
                "aligned_no_split": Bin.values("aligned_no_split"),
                "cross16_two_segments": Bin.values("cross16_two_segments"),
                "cross_page_uq_pa": Bin.values("cross_page_uq_pa"),
                "cross16_pa_high_plus16": Bin.values("cross16_pa_high_plus16"),
                "wline_zero_non_cross16": Bin.values("wline_zero_non_cross16"),
                "wline_clear_cross16": Bin.values("wline_clear_cross16"),
            },
            goal=GOAL,
            description="[CK-WRITE-SPLIT] 对齐/跨16B 两段/跨页第二页 PA 来源/wline 条件（计数来源：实际激励+ DUT 实测 writeToSbuffer）",
        ),
        CoverPointDef(
            "write_rotate",
            {
                "offset_zero": Bin.values("offset_zero"),
                "offset_nonzero": Bin.values("offset_nonzero"),
            },
            goal=GOAL,
            description="[CK-WRITE-SPLIT] vaddr 低 4 位 data/mask 旋转（计数来源：实际激励+ DUT 实测 writeToSbuffer data/mask）",
        ),
        CoverPointDef(
            "split_credit",
            {
                "single_credit_for_split": Bin.values("single_credit_for_split"),
            },
            goal=GOAL,
            description="[CK-WRITE-SPLIT] 跨 16B 两段仅产生一个普通 credit（计数来源：比较事件独立信用账本）",
        ),
        CoverPointDef(
            "uq_ready_condition",
            {
                "ready_when_match_not_full": Bin.values("ready_when_match_not_full"),
                "not_ready_when_full": Bin.values("not_ready_when_full"),
                "not_ready_on_redirect": Bin.values("not_ready_on_redirect"),
            },
            goal=GOAL,
            description="[CK-WRITE-UQ] unalignQueueReq ready 依赖 !full、!redirect_valid 与 sqIdx==addrReadyPtr（计数来源：DUT 实测 ready）",
        ),
        CoverPointDef(
            "uq_order",
            {
                "two_entries_fifo_order": Bin.values("two_entries_fifo_order"),
                "deq_fire_releases_head": Bin.values("deq_fire_releases_head"),
            },
            goal=GOAL,
            description="[CK-WRITE-UQ] 2 项按入队顺序 head 输出且 deq fire 才出队（计数来源：DUT 实测第二页 PA/顺序）",
        ),
        CoverPointDef(
            "uq_cancel_reuse",
            {
                "redirect_cancels_tail": Bin.values("redirect_cancels_tail"),
                "redirect_keeps_survivor": Bin.values("redirect_keeps_survivor"),
                "reused_slot_correct_pa": Bin.values("reused_slot_correct_pa"),
            },
            goal=GOAL,
            description="[CK-WRITE-UQ] redirect 按 sqIdx/flag 取消、幸存保持与槽复用第二页 PA（计数来源：DUT 实测+独立预期）",
        ),
    ),
    goal=GOAL,
    description="FG-WRITE：Sbuffer 写请求内容、跨 16B/跨页拆分与 UnalignQueue（FC-WRITE-SBUF, FC-WRITE-SPLIT, FC-WRITE-UQ）",
)

FG_FORWARD = CoverGroupDef(
    "FG-FORWARD",
    (
        CoverPointDef(
            "fwd_pipe_timing",
            {
                "two_cycle_response": Bin.values("two_cycle_response"),
                "back_to_back_queries": Bin.values("back_to_back_queries"),
            },
            goal=GOAL,
            description="[CK-FWD-PIPE] s0Req.valid 后固定两拍 s2Resp_valid 与连续查询（计数来源：DUT 实测 forward s2Resp 相位）",
        ),
        CoverPointDef(
            "fwd_pipe_kill",
            {
                "s1kill_suppresses": Bin.values("s1kill_suppresses"),
                "no_s1resp": Bin.values("no_s1resp"),
            },
            goal=GOAL,
            description="[CK-FWD-PIPE] s1Kill 撤销对应响应且无 s1Resp 额外输出（计数来源：DUT 实测 s1Kill/s2Resp）",
        ),
        CoverPointDef(
            "fwd_match_select",
            {
                "youngest_older_selected": Bin.values("youngest_older_selected"),
                "no_match_no_hit": Bin.values("no_match_no_hit"),
                "multi_hit_incomplete_replay": Bin.values("multi_hit_incomplete_replay"),
            },
            goal=GOAL,
            description="[CK-FWD-MATCH] 最年轻 older 候选选择、无匹配不命中、multi-hit 不全覆盖需重放（计数来源：DUT 实测 s2Resp 标志）",
        ),
        CoverPointDef(
            "fwd_match_special",
            {
                "wrap_flag_match": Bin.values("wrap_flag_match"),
                "cbo_zero_forward": Bin.values("cbo_zero_forward"),
                "cbo_nonzero_no_data": Bin.values("cbo_nonzero_no_data"),
                "uq_second_page_match": Bin.values("uq_second_page_match"),
                "uq_cancelled_no_match": Bin.values("uq_cancelled_no_match"),
                "cross16_match": Bin.values("cross16_match"),
            },
            goal=GOAL,
            description="[CK-FWD-MATCH] 回绕 flag/CBO zero 与非 zero/UQ 第二页与取消/跨16B 匹配（计数来源：DUT 实测 s2Resp）",
        ),
        CoverPointDef(
            "fwd_out_bytes",
            {
                "forward_data_returned": Bin.values("forward_data_returned"),
                "forward_mask_exact": Bin.values("forward_mask_exact"),
            },
            goal=GOAL,
            description="[CK-FWD-OUT] forwardData/Mask 按 offset/size 旋转且仅返回有效字节（计数来源：DUT 实测 s2Resp 字段）",
        ),
        CoverPointDef(
            "fwd_out_invalid",
            {
                "data_invalid_reported": Bin.values("data_invalid_reported"),
                "addr_invalid_strict_wait": Bin.values("addr_invalid_strict_wait"),
                "addr_invalid_wait_sqidx": Bin.values("addr_invalid_wait_sqidx"),
                "va_pa_mismatch_replay": Bin.values("va_pa_mismatch_replay"),
            },
            goal=GOAL,
            description="[CK-FWD-OUT] dataInvalid/addrInvalid/waitSqIdx 与 VA-PA 不一致 matchInvalid 重放（计数来源：DUT 实测 s2Resp 标志）",
        ),
    ),
    (
        CrossDef(
            "fwd_pipe_timing_x_kill",
            ("fwd_pipe_timing", "fwd_pipe_kill"),
            goal=GOAL,
            description="[CK-FWD-PIPE] 两拍/连续查询与 s1Kill/无 s1Resp 的交叉命中条件（计数来源：DUT 实测 s2Resp 与 kill 输入）",
        ),
    ),
    goal=GOAL,
    description="FG-FORWARD：三阶段 Load forward 查询、最年轻匹配、数据/掩码输出与 PA 安全（FC-FWD-PIPE, FC-FWD-MATCH, FC-FWD-OUT）",
)

FG_SPECIAL = CoverGroupDef(
    "FG-SPECIAL",
    (
        CoverPointDef(
            "uncache_req",
            {
                "nc_req_sent": Bin.values("nc_req_sent"),
                "mmio_req_sent": Bin.values("mmio_req_sent"),
                "mmio_busy_high": Bin.values("mmio_busy_high"),
                "no_sbuf_write": Bin.values("no_sbuf_write"),
            },
            goal=GOAL,
            description="[CK-SPECIAL-NC] NC/MMIO 请求字段、mmioBusy 与不写 Sbuffer（计数来源：DUT 实测 toUncacheBuffer/toRob_mmioBusy）",
        ),
        CoverPointDef(
            "uncache_completion",
            {
                "nc_idresp_finish": Bin.values("nc_idresp_finish"),
                "mmio_resp_then_wb": Bin.values("mmio_resp_then_wb"),
                "idresp_is2lq_ignored": Bin.values("idresp_is2lq_ignored"),
                "request_held_under_backpressure": Bin.values("request_held_under_backpressure"),
            },
            goal=GOAL,
            description="[CK-SPECIAL-NC] NC idResp(!is2lq) 结束、MMIO resp 后 WB、is2lq 噪声与背压保持（计数来源：DUT 实测）",
        ),
        CoverPointDef(
            "cbo_type",
            {
                "clean": Bin.values("clean"),
                "flush": Bin.values("flush"),
                "inval": Bin.values("inval"),
                "zero": Bin.values("zero"),
            },
            goal=GOAL,
            description="[CK-SPECIAL-CBO] clean/flush/inval/zero 四类 CBO（计数来源：实际激励 cboType）",
        ),
        CoverPointDef(
            "cbo_sequence",
            {
                "flush_then_dcache_req": Bin.values("flush_then_dcache_req"),
                "dcache_resp_then_wb": Bin.values("dcache_resp_then_wb"),
                "denied_maps_access_fault": Bin.values("denied_maps_access_fault"),
                "corrupt_maps_hardware_error": Bin.values("corrupt_maps_hardware_error"),
                "no_ordinary_sbuf_data": Bin.values("no_ordinary_sbuf_data"),
            },
            goal=GOAL,
            description="[CK-SPECIAL-CBO] flush/drain→DCache req/resp→WB 序列与 denied/corrupt 异常映射（计数来源：DUT 实测）",
        ),
        CoverPointDef(
            "cbo_backpressure",
            {
                "req_resp_wb_held": Bin.values("req_resp_wb_held"),
            },
            goal=GOAL,
            description="[CK-SPECIAL-CBO] CBO 请求/响应/写回背压期间 valid/bits 保持（计数来源：DUT 实测）",
        ),
        CoverPointDef(
            "exc_side_effect",
            {
                "no_write_request": Bin.values("no_write_request"),
            },
            goal=GOAL,
            description="[CK-SPECIAL-EXC] hasException 项无 Sbuffer/Uncache/DCache 写请求副作用（计数来源：DUT 实测）",
        ),
        CoverPointDef(
            "exc_report",
            {
                "exported_fields_match": Bin.values("exported_fields_match"),
                "held_until_wb_fire": Bin.values("held_until_wb_fire"),
                "reported_once": Bin.values("reported_once"),
            },
            goal=GOAL,
            description="[CK-SPECIAL-EXC] 独立预期+比较事件：已导出 exceptionInfo/writeBack 字段一致、writeBack 背压下异常报告保持至可 fire 且恰好报告一次（计数来源：独立预期+比较事件；DUT 实测缺失输出/违例分布单设 DIAG-EXC-REPORT，不替代比较 FAIL）",
        ),
        CoverPointDef(
            "wb_hold",
            {
                "valid_bits_stable_under_backpressure": Bin.values("valid_bits_stable_under_backpressure"),
            },
            goal=GOAL,
            description="[CK-SPECIAL-WB] writeBack/exceptionInfo 背压期间 valid/bits 稳定（计数来源：DUT 实测）",
        ),
        CoverPointDef(
            "wb_complete",
            {
                "exactly_once_after_ready": Bin.values("exactly_once_after_ready"),
            },
            goal=GOAL,
            description="[CK-SPECIAL-WB] 背压解除后 writeBack 恰好完成一次（计数来源：比较事件独立握手账本）",
        ),
        CoverPointDef(
            "wb_sync",
            {
                "exception_info_same_cycle": Bin.values("exception_info_same_cycle"),
            },
            goal=GOAL,
            description="[CK-SPECIAL-WB] exceptionInfo 与 writeBack 同轮有效且字段一致（计数来源：DUT 实测同拍快照）",
        ),
        CoverPointDef(
            "wb_forcewrite",
            {
                "force_write_observed_high": Bin.values("force_write_observed_high"),
                "force_write_observed_clear": Bin.values("force_write_observed_clear"),
            },
            goal=GOAL,
            description="[CK-SPECIAL-WB] sbufferCtrl.req.forceWrite 公开输出置位/清零现象观测，精确阈值保持 open（计数来源：DUT 实测）",
        ),
    ),
    goal=GOAL,
    description="FG-SPECIAL：NC/IO/CBO 请求响应写回、异常与写回背压（FC-SPECIAL-NC, FC-SPECIAL-CBO, FC-SPECIAL-EXC, FC-SPECIAL-WB）",
)

FG_ZERO = CoverGroupDef(
    "FG-ZERO",
    (
        CoverPointDef(
            "zero_write",
            {
                "zero_write_first": Bin.values("zero_write_first"),
                "wline_set_non_cross16": Bin.values("wline_set_non_cross16"),
                "zero_data_mask_all_zero": Bin.values("zero_data_mask_all_zero"),
                "old_ordinary_resident_order": Bin.values("old_ordinary_resident_order"),
            },
            goal=GOAL,
            description="[CK-ZERO-SEQ] CBO.zero 全零 wline 写先行与老普通项驻留顺序（计数来源：DUT 实测 writeToSbuffer）",
        ),
        CoverPointDef(
            "zero_sequence",
            {
                "flush_after_zero_write": Bin.values("flush_after_zero_write"),
                "wb_after_drain": Bin.values("wb_after_drain"),
                "no_ordinary_credit": Bin.values("no_ordinary_credit"),
            },
            goal=GOAL,
            description="[CK-ZERO-SEQ] 零写后 flush/empty drain 再 WB/释放且不产生普通 credit（计数来源：DUT 实测+比较事件）",
        ),
    ),
    goal=GOAL,
    description="FG-ZERO：CBO.zero 写零、Sbuffer flush drain 与释放顺序（FC-ZERO-SEQ）",
)

FG_RECOVER = CoverGroupDef(
    "FG-RECOVER",
    (
        CoverPointDef(
            "recover_proto",
            {
                "stall_with_redirect_ptr": Bin.values("stall_with_redirect_ptr"),
                "stall_drops_after_recovery": Bin.values("stall_drops_after_recovery"),
                "redirect_ptr_valid_tail": Bin.values("redirect_ptr_valid_tail"),
                "consecutive_redirect": Bin.values("consecutive_redirect"),
            },
            goal=GOAL,
            description="[CK-RECOVER-PROTO] stall 与 sqRedirectPtr 协议、胜利尾、连续 redirect（计数来源：DUT 实测 toLsqEnqCtrl）",
        ),
        CoverPointDef(
            "redirect_context",
            {
                "redirect_head": Bin.values("redirect_head"),
                "redirect_middle": Bin.values("redirect_middle"),
                "redirect_tail": Bin.values("redirect_tail"),
            },
            goal=GOAL,
            description="[CK-RECOVER-PROTO] redirect 指针位置类别（计数来源：实际激励 io_redirect）",
        ),
        CoverPointDef(
            "recover_reuse",
            {
                "cancelled_no_ghost": Bin.values("cancelled_no_ghost"),
                "survivor_committed_kept": Bin.values("survivor_committed_kept"),
                "same_slot_new_uid_once": Bin.values("same_slot_new_uid_once"),
                "cancelled_no_forward_hit": Bin.values("cancelled_no_forward_hit"),
            },
            goal=GOAL,
            description="[CK-RECOVER-REUSE] 取消项无 ghost/forward 命中、幸存保持、同槽新 UID 恰好完成一次（计数来源：DUT 实测+比较事件）",
        ),
        CoverPointDef(
            "recover_uq",
            {
                "ready_zero_on_redirect": Bin.values("ready_zero_on_redirect"),
                "cancel_tail_entries": Bin.values("cancel_tail_entries"),
                "survivor_order_kept": Bin.values("survivor_order_kept"),
                "reuse_second_pa_correct": Bin.values("reuse_second_pa_correct"),
                "cancelled_second_no_forward": Bin.values("cancelled_second_no_forward"),
            },
            goal=GOAL,
            description="[CK-RECOVER-UQ] redirect 当拍 ready=0、按 sqIdx/flag 取消尾部、幸存顺序、复用第二页 PA、取消项不命中（计数来源：DUT 实测）",
        ),
    ),
    goal=GOAL,
    description="FG-RECOVER：redirect 恢复状态机、取消后缀、sqRedirectPtr/stall 与槽复用（FC-RECOVER-PROTO, FC-RECOVER-REUSE, FC-RECOVER-UQ）",
)

FG_CAPACITY = CoverGroupDef(
    "FG-CAPACITY",
    (
        CoverPointDef(
            "capacity_boundary",
            {
                "accepted_within_capacity": Bin.values("accepted_within_capacity"),
                "full_released_new_uid_completed": Bin.values("full_released_new_uid_completed"),
                "empty_and_upper_constraint": Bin.values("empty_and_upper_constraint"),
            },
            goal=GOAL,
            description="[CK-CAP-FULL] 容量内接受/完成、full 释放后新 UID 完成、empty 与 physicalUpper 约束（计数来源：DUT 实测；精确 full 阈值/Parameters open，full 置位观测因合法 64 槽窗口下当前 RTL 不可达而保留为 DIAG-CAPACITY-OPEN 诊断记录与 CHECKPOINT_GAPS，不伪造命中、不降低组 goal）",
        ),
        CoverPointDef(
            "drain_outcome",
            {
                "all_uids_once": Bin.values("all_uids_once"),
                "empty_after_stop_issue": Bin.values("empty_after_stop_issue"),
                "full_release_new_alloc": Bin.values("full_release_new_alloc"),
                "force_write_observed": Bin.values("force_write_observed"),
            },
            goal=GOAL,
            description="[CK-CAP-DRAIN] 停止发射后全部 UID 完成一次并排空、full 释放后再分配、forceWrite 公开观测（计数来源：DUT 实测+比较事件）",
        ),
    ),
    goal=GOAL,
    description="FG-CAPACITY：物理/虚拟容量、full/empty、forceWrite 与有界排空（FC-CAP-FULL, FC-CAP-DRAIN）",
)

FG_CONCURRENT = CoverGroupDef(
    "FG-CONCURRENT",
    (
        CoverPointDef(
            "concurrent_stream",
            {
                "mixed_dispatch_sta_std": Bin.values("mixed_dispatch_sta_std"),
                "mixed_ordinary_special": Bin.values("mixed_ordinary_special"),
                "forward_during_store": Bin.values("forward_during_store"),
                "backpressure_mix": Bin.values("backpressure_mix"),
                "redirect_reuse_mix": Bin.values("redirect_reuse_mix"),
                "wrap_multiple_rounds": Bin.values("wrap_multiple_rounds"),
            },
            goal=GOAL,
            description="[CK-CONCURRENT] 固定种子合法并发混合流类别（计数来源：实际激励记录）",
        ),
        CoverPointDef(
            "concurrent_outcome",
            {
                "ledger_exact_once": Bin.values("ledger_exact_once"),
                "no_cross_slot_pollution": Bin.values("no_cross_slot_pollution"),
                "drained_empty": Bin.values("drained_empty"),
                "seed_reproducible": Bin.values("seed_reproducible"),
            },
            goal=GOAL,
            description="[CK-CONCURRENT] 独立 UID/地址/数据账本一致、无跨槽污染、最终排空与固定种子可复现（计数来源：比较事件）",
        ),
        CoverPointDef(
            "fault_invariant",
            {
                "invariants_hold_all_cycles": Bin.values("invariants_hold_all_cycles"),
                "no_nc_cross16": Bin.values("no_nc_cross16"),
                "sbuf_port_order": Bin.values("sbuf_port_order"),
                "credit_no_deficit": Bin.values("credit_no_deficit"),
                "pointer_in_bounds": Bin.values("pointer_in_bounds"),
                "no_double_deq": Bin.values("no_double_deq"),
            },
            goal=GOAL,
            description="[CK-FAULT] 合法域公开输出不变量持续成立（计数来源：比较事件不变量检查；非法探针与不可达证明保持 gap/out-of-domain）",
        ),
    ),
    goal=GOAL,
    description="FG-CONCURRENT：合法并发混合流身份守恒与可观察故障/非法域分类（FC-CONCURRENT, FC-FAULT）",
)


FORMAL_GROUPS: dict[str, CoverGroupDef] = {
    "FG-CLK-RESET": FG_CLK_RESET,
    "FG-DISPATCH": FG_DISPATCH,
    "FG-PERMIT": FG_PERMIT,
    "FG-RETIRE": FG_RETIRE,
    "FG-CREDIT": FG_CREDIT,
    "FG-READY": FG_READY,
    "FG-WRITE": FG_WRITE,
    "FG-FORWARD": FG_FORWARD,
    "FG-SPECIAL": FG_SPECIAL,
    "FG-ZERO": FG_ZERO,
    "FG-RECOVER": FG_RECOVER,
    "FG-CAPACITY": FG_CAPACITY,
    "FG-CONCURRENT": FG_CONCURRENT,
}

# ---------------------------------------------------------------------------
# Diagnostic groups: capture=False. Distribution only, never formal goal.
# Toffee 2.5 requires a positive-weight point in every group; capture=False
# keeps these groups out of managed functional-coverage aggregation.
# ---------------------------------------------------------------------------

DIAG_RESET_STALE = CoverGroupDef(
    "DIAG-RESET-STALE",
    (
        CoverPointDef(
            "stale_after_reset",
            {
                "stale_output_after_reset": Bin.values("stale_output_after_reset"),
                "old_uid_completed_after_reset": Bin.values("old_uid_completed_after_reset"),
            },
            weight=1,
            goal=GOAL,
            description="诊断分布：reset 后旧 UID 输出/完成（规格禁止，比较器判错，不要求出现）",
        ),
    ),
    goal=GOAL,
    description="辅助诊断组（capture=False）：复位后陈旧输出分布",
)

DIAG_DUPLICATE = CoverGroupDef(
    "DIAG-DUPLICATE",
    (
        CoverPointDef(
            "completion_anomaly",
            {
                "duplicate_completion": Bin.values("duplicate_completion"),
                "extra_output_after_settle": Bin.values("extra_output_after_settle"),
                "cancelled_ghost_output": Bin.values("cancelled_ghost_output"),
            },
            weight=1,
            goal=GOAL,
            description="诊断分布：重复完成/窗口后额外输出/取消项 ghost（规格禁止，比较器判错）",
        ),
    ),
    goal=GOAL,
    description="辅助诊断组（capture=False）：完成计数异常分布",
)

DIAG_SPECIAL_SIDE_EFFECT = CoverGroupDef(
    "DIAG-SPECIAL-SIDE-EFFECT",
    (
        CoverPointDef(
            "forbidden_side_effect",
            {
                "unexpected_sbuf_write_for_special": Bin.values("unexpected_sbuf_write_for_special"),
                "unexpected_dcache_req_for_zero": Bin.values("unexpected_dcache_req_for_zero"),
                "ordinary_credit_for_zero": Bin.values("ordinary_credit_for_zero"),
            },
            weight=1,
            goal=GOAL,
            description="诊断分布：特殊项/zero 禁止副作用（规格禁止，比较器判错）",
        ),
    ),
    goal=GOAL,
    description="辅助诊断组（capture=False）：禁止副作用分布",
)

DIAG_UNOBSERVED_GAPS = CoverGroupDef(
    "DIAG-UNOBSERVED-GAPS",
    (
        CoverPointDef(
            "gap_boundary",
            {
                "internal_snapshot_unobserved": Bin.values("internal_snapshot_unobserved"),
                "uncache_error_id_unobserved": Bin.values("uncache_error_id_unobserved"),
                "exception_metadata_unobserved": Bin.values("exception_metadata_unobserved"),
                "prefetch_unobserved": Bin.values("prefetch_unobserved"),
                "vecinactive_constant": Bin.values("vecinactive_constant"),
                "perf_threshold_unresolved": Bin.values("perf_threshold_unresolved"),
                "assertion_reachability_unproven": Bin.values("assertion_reachability_unproven"),
                "forcewrite_threshold_unresolved": Bin.values("forcewrite_threshold_unresolved"),
            },
            weight=1,
            goal=GOAL,
            description="诊断分布：未导出/参数缺失/待确认边界登记，不作为正式功能命中",
        ),
    ),
    goal=GOAL,
    description="辅助诊断组（capture=False）：观察与参数缺口登记",
)

DIAG_EXC_REPORT = CoverGroupDef(
    "DIAG-EXC-REPORT",
    (
        CoverPointDef(
            "report_observation",
            {
                "dut_report_valid_observed": Bin.values("dut_report_valid_observed"),
                "dut_report_valid_missing": Bin.values("dut_report_valid_missing"),
                "dut_fields_match_observed": Bin.values("dut_fields_match_observed"),
                "dut_fields_mismatch_or_missing": Bin.values("dut_fields_mismatch_or_missing"),
            },
            weight=1,
            goal=GOAL,
            description="诊断分布（capture=False，weight=0 口径）：FG-SPECIAL.exc_report 比较点上的 DUT 实测输出，记录 BUG-003 下 valid 缺失/报告出现及已导出字段实测分布；不要求违例出现才算达标",
        ),
    ),
    goal=GOAL,
    description="辅助诊断组（capture=False/weight=0 口径）：异常报告行为的 DUT 实测/违例分布（BUG-003），不参与正式目标",
)

DIAG_CAPACITY_OPEN = CoverGroupDef(
    "DIAG-CAPACITY-OPEN",
    (
        CoverPointDef(
            "full_boundary_observation",
            {
                "full_asserted_observed": Bin.values("full_asserted_observed"),
                "full_not_asserted_at_64_slot_window": Bin.values("full_not_asserted_at_64_slot_window"),
            },
            weight=1,
            goal=GOAL,
            description="诊断分布（capture=False，weight=0 口径）：FC-CAP-FULL basis=open，记录合法 64 槽窗口下 io_sqFull 实测 0/1；full_asserted_observed 在 PhysicalStoreQueue.sv:15935 io_full=allowEnqueue_REG>8'h80 下不可达，不作为正式命中",
        ),
        CoverPointDef(
            "open_basis",
            {
                "threshold_parameters_missing": Bin.values("threshold_parameters_missing"),
            },
            weight=1,
            goal=GOAL,
            description="诊断分布（capture=False，weight=0 口径）：FC-CAP-FULL 精确 full 阈值与 Parameters.scala/DefaultConfig 合同缺失的开放依据登记",
        ),
    ),
    goal=GOAL,
    description="辅助诊断组（capture=False/weight=0 口径）：FG-CAPACITY.capacity_boundary.full_asserted_observed 的 basis=open 边界记录，不参与正式目标",
)

DIAGNOSTIC_GROUPS: dict[str, CoverGroupDef] = {
    "DIAG-RESET-STALE": DIAG_RESET_STALE,
    "DIAG-DUPLICATE": DIAG_DUPLICATE,
    "DIAG-SPECIAL-SIDE-EFFECT": DIAG_SPECIAL_SIDE_EFFECT,
    "DIAG-UNOBSERVED-GAPS": DIAG_UNOBSERVED_GAPS,
    "DIAG-EXC-REPORT": DIAG_EXC_REPORT,
    "DIAG-CAPACITY-OPEN": DIAG_CAPACITY_OPEN,
}

# ---------------------------------------------------------------------------
# Sampling interface declarations
# ---------------------------------------------------------------------------

# Observed signals / transaction attributes per formal group. These names are
# the snapshot keys supplied to StoreQueueCoverage.sample().
GROUP_OBSERVATIONS: dict[str, str] = {
    "FG-CLK-RESET": "reset/clock 前态、io_sqEmpty、io_sqFull、io_toLsqEnqCtrl_sqRecoverStall、各有效输出与 UID 账本",
    "FG-DISPATCH": "io_enq_req_0..7 valid/needAlloc/uop.robIdx/uop.numLsElem/reqEndPtr、后续 STA/STD/写出/释放与 sqDeq/sqEmpty",
    "FG-PERMIT": "io_fromRob_robHeadPtr、preCommit/retired 边界、writeToSbuffer/toUncacheBuffer req、writeBack、sqDeq/sqDeqPtr",
    "FG-RETIRE": "io_sqEmpty、io_sqDeqPtr、io_physicalUpperSqIdx、writeToSbuffer/Uncache/WB 握手与 payload、UID 完成事件",
    "FG-CREDIT": "writeToSbuffer valid&ready fire、sqDeq_valid/bits、io_sqDeqPtr、writeBack/uncache idResp/resp 完成事件",
    "FG-READY": "io_fromStoreUnit_storeAddrIn_*/storeAddrInRe_*、io_storeDataIn_*、io_toLoadQueue_*ReadySqPtr/Vec、io_physicalUpperSqIdx、io_sqDeqPtr",
    "FG-WRITE": "io_writeToSbuffer_req_0/1 valid/bits/ready、io_sbufferCtrl、io_sqDeqPtr/sqDeq、io_fromStoreUnit_unalignQueueReq_*_ready",
    "FG-FORWARD": "io_forward_0..2 s0Req/s1Req/s1Kill/s2Resp valid/forwardMask/forwardData/forwardInvalid/matchInvalid/addrInvalid/dataInvalid",
    "FG-SPECIAL": "io_toUncacheBuffer req/idResp/resp、io_toDCache req/resp、io_sbufferCtrl、io_writeBack、io_exceptionInfo、io_toRob_mmioBusy",
    "FG-ZERO": "io_writeToSbuffer 零写 data/mask/wline/addr/fire、io_sbufferCtrl_req_flush/resp_empty、io_writeBack、sqDeqPtr/sqDeq、sqEmpty",
    "FG-RECOVER": "io_redirect、io_toLsqEnqCtrl_sqRedirectPtr_valid/bits、sqRecoverStall、下游 handshake、forward s2Resp、sqDeqPtr/sqEmpty",
    "FG-CAPACITY": "io_sqFull、io_sqEmpty、io_physicalUpperSqIdx、io_sqDeqPtr、下游完成、sbufferCtrl.req.forceWrite",
    "FG-CONCURRENT": "逐拍全部公开输入/输出与独立 UID/地址/数据账本；固定种子与不变量检查结果",
}

GROUP_SAMPLING_PHASE: dict[str, str] = {
    "FG-CLK-RESET": "reset 有效沿、释放后每个上升沿及新 UID 完成握手上升沿",
    "FG-DISPATCH": "dispatch 有效拍上升沿、STA/STD/写出/释放握手上升沿与 sqDeq 寄存拍",
    "FG-PERMIT": "每拍上升沿的写请求/writeBack/sqDeq/sqDeqPtr 与许可边界拍",
    "FG-RETIRE": "每拍上升沿采样 sqEmpty/指针/下游握手，fire 后下一拍核对",
    "FG-CREDIT": "每拍上升沿采样信用余额、sqDeq 输出与 writeToSbuffer fire，T+1 拍核对",
    "FG-READY": "STA/STD valid 拍写入、storeAddrInRe 与前一拍 STA 配对、ready 位图一拍相位拍",
    "FG-WRITE": "每拍采样 writeToSbuffer valid/bits/ready，副作用仅在 valid&ready 上升沿记账",
    "FG-FORWARD": "s0Req 有效拍采样查询，s0 后第 2 个上升沿采样 s2Resp，s1Kill 在 s1 拍采样",
    "FG-SPECIAL": "req/idResp/resp/writeBack 各自握手上升沿与 mmioBusy 每拍；CBO flush/resp_empty/toDCache 握手沿",
    "FG-ZERO": "零写 fire、sbufferCtrl flush/resp_empty 与 writeBack 握手上升沿",
    "FG-RECOVER": "redirect 有效拍与恢复状态机每拍采样 stall/redirectPtr，恢复前后每个输出握手沿",
    "FG-CAPACITY": "每拍上升沿采样 full/empty/physicalUpperSqIdx/sqDeqPtr 与完成握手",
    "FG-CONCURRENT": "固定种子运行中逐拍采样全部公开输入/输出并在各自握手上升沿记账",
}

GROUP_SOURCE_KIND: dict[str, str] = {
    "FG-CLK-RESET": "实际激励 + DUT 实测 + 比较事件",
    "FG-DISPATCH": "实际激励 + 独立预期 + DUT 实测",
    "FG-PERMIT": "实际激励 + 独立预期 + DUT 实测 + 比较事件",
    "FG-RETIRE": "DUT 实测 + 比较事件",
    "FG-CREDIT": "实际激励 + 独立预期 + DUT 实测 + 比较事件",
    "FG-READY": "实际激励 + 独立预期 + DUT 实测 + 比较事件",
    "FG-WRITE": "实际激励 + 独立预期 + DUT 实测 + 比较事件",
    "FG-FORWARD": "实际激励 + 独立预期 + DUT 实测 + 比较事件",
    "FG-SPECIAL": "实际激励 + 独立预期 + DUT 实测 + 比较事件",
    "FG-ZERO": "实际激励 + 独立预期 + DUT 实测 + 比较事件",
    "FG-RECOVER": "实际激励 + 独立预期 + DUT 实测 + 比较事件",
    "FG-CAPACITY": "实际激励 + 独立预期 + DUT 实测 + 比较事件",
    "FG-CONCURRENT": "实际激励 + 独立预期 + DUT 实测 + 比较事件",
}


def _point_names(defn: CoverGroupDef) -> tuple[str, ...]:
    return tuple(point.name for point in defn.points)


# Explicit sampling keys expected by StoreQueueCoverage.sample() per group.
SAMPLE_KEYS: dict[str, tuple[str, ...]] = {
    group_id: _point_names(defn) for group_id, defn in FORMAL_GROUPS.items()
}


# Explicit manual sampling entry method per group. Each group uses one
# sampling path: a transaction snapshot taken by the monitor in the same
# consumer path that performs independent comparison.
GROUP_SAMPLER_METHOD: dict[str, str] = {
    "FG-CLK-RESET": "sample_fg_clk_reset",
    "FG-DISPATCH": "sample_fg_dispatch",
    "FG-PERMIT": "sample_fg_permit",
    "FG-RETIRE": "sample_fg_retire",
    "FG-CREDIT": "sample_fg_credit",
    "FG-READY": "sample_fg_ready",
    "FG-WRITE": "sample_fg_write",
    "FG-FORWARD": "sample_fg_forward",
    "FG-SPECIAL": "sample_fg_special",
    "FG-ZERO": "sample_fg_zero",
    "FG-RECOVER": "sample_fg_recover",
    "FG-CAPACITY": "sample_fg_capacity",
    "FG-CONCURRENT": "sample_fg_concurrent",
    "DIAG-RESET-STALE": "sample_diag_reset_stale",
    "DIAG-DUPLICATE": "sample_diag_duplicate",
    "DIAG-SPECIAL-SIDE-EFFECT": "sample_diag_special_side_effect",
    "DIAG-UNOBSERVED-GAPS": "sample_diag_unobserved_gaps",
    "DIAG-EXC-REPORT": "sample_diag_exc_report",
    "DIAG-CAPACITY-OPEN": "sample_diag_capacity_open",
}


class StoreQueueCoverage:
    """Instantiated coverage model with explicit per-group sampling entries.

    Formal groups are instantiated with default capture=True and goal=100.
    Diagnostic groups are instantiated with capture=False and weight=0.
    The environment/monitor calls the matching `sample_<group>` method (or
    `sample(group_id, snapshot)`) from the same consumer path that performs
    independent comparison.
    """

    def __init__(self) -> None:
        self.fg_clk_reset = FG_CLK_RESET.instantiate("StoreQueue.FG-CLK-RESET")
        self.fg_dispatch = FG_DISPATCH.instantiate("StoreQueue.FG-DISPATCH")
        self.fg_permit = FG_PERMIT.instantiate("StoreQueue.FG-PERMIT")
        self.fg_retire = FG_RETIRE.instantiate("StoreQueue.FG-RETIRE")
        self.fg_credit = FG_CREDIT.instantiate("StoreQueue.FG-CREDIT")
        self.fg_ready = FG_READY.instantiate("StoreQueue.FG-READY")
        self.fg_write = FG_WRITE.instantiate("StoreQueue.FG-WRITE")
        self.fg_forward = FG_FORWARD.instantiate("StoreQueue.FG-FORWARD")
        self.fg_special = FG_SPECIAL.instantiate("StoreQueue.FG-SPECIAL")
        self.fg_zero = FG_ZERO.instantiate("StoreQueue.FG-ZERO")
        self.fg_recover = FG_RECOVER.instantiate("StoreQueue.FG-RECOVER")
        self.fg_capacity = FG_CAPACITY.instantiate("StoreQueue.FG-CAPACITY")
        self.fg_concurrent = FG_CONCURRENT.instantiate("StoreQueue.FG-CONCURRENT")
        self.diag_reset_stale = DIAG_RESET_STALE.instantiate(
            "StoreQueue.DIAG-RESET-STALE", capture=False
        )
        self.diag_duplicate = DIAG_DUPLICATE.instantiate(
            "StoreQueue.DIAG-DUPLICATE", capture=False
        )
        self.diag_special_side_effect = DIAG_SPECIAL_SIDE_EFFECT.instantiate(
            "StoreQueue.DIAG-SPECIAL-SIDE-EFFECT", capture=False
        )
        self.diag_unobserved_gaps = DIAG_UNOBSERVED_GAPS.instantiate(
            "StoreQueue.DIAG-UNOBSERVED-GAPS", capture=False
        )
        self.diag_exc_report = DIAG_EXC_REPORT.instantiate(
            "StoreQueue.DIAG-EXC-REPORT", capture=False
        )
        self.diag_capacity_open = DIAG_CAPACITY_OPEN.instantiate(
            "StoreQueue.DIAG-CAPACITY-OPEN", capture=False
        )
        self.formal = {
            "FG-CLK-RESET": self.fg_clk_reset,
            "FG-DISPATCH": self.fg_dispatch,
            "FG-PERMIT": self.fg_permit,
            "FG-RETIRE": self.fg_retire,
            "FG-CREDIT": self.fg_credit,
            "FG-READY": self.fg_ready,
            "FG-WRITE": self.fg_write,
            "FG-FORWARD": self.fg_forward,
            "FG-SPECIAL": self.fg_special,
            "FG-ZERO": self.fg_zero,
            "FG-RECOVER": self.fg_recover,
            "FG-CAPACITY": self.fg_capacity,
            "FG-CONCURRENT": self.fg_concurrent,
        }
        self.diagnostic = {
            "DIAG-RESET-STALE": self.diag_reset_stale,
            "DIAG-DUPLICATE": self.diag_duplicate,
            "DIAG-SPECIAL-SIDE-EFFECT": self.diag_special_side_effect,
            "DIAG-UNOBSERVED-GAPS": self.diag_unobserved_gaps,
            "DIAG-EXC-REPORT": self.diag_exc_report,
            "DIAG-CAPACITY-OPEN": self.diag_capacity_open,
        }
        self.groups = {**self.formal, **self.diagnostic}
        self._samplers = {
            group_id: getattr(self, GROUP_SAMPLER_METHOD[group_id])
            for group_id in self.groups
        }

    # -- explicit manual sampling entries (one transaction snapshot per group) --

    def sample_fg_clk_reset(self, snapshot, *, metadata=None, details=True):
        return self.fg_clk_reset.sample(snapshot, metadata=metadata, details=details)

    def sample_fg_dispatch(self, snapshot, *, metadata=None, details=True):
        return self.fg_dispatch.sample(snapshot, metadata=metadata, details=details)

    def sample_fg_permit(self, snapshot, *, metadata=None, details=True):
        return self.fg_permit.sample(snapshot, metadata=metadata, details=details)

    def sample_fg_retire(self, snapshot, *, metadata=None, details=True):
        return self.fg_retire.sample(snapshot, metadata=metadata, details=details)

    def sample_fg_credit(self, snapshot, *, metadata=None, details=True):
        return self.fg_credit.sample(snapshot, metadata=metadata, details=details)

    def sample_fg_ready(self, snapshot, *, metadata=None, details=True):
        return self.fg_ready.sample(snapshot, metadata=metadata, details=details)

    def sample_fg_write(self, snapshot, *, metadata=None, details=True):
        return self.fg_write.sample(snapshot, metadata=metadata, details=details)

    def sample_fg_forward(self, snapshot, *, metadata=None, details=True):
        return self.fg_forward.sample(snapshot, metadata=metadata, details=details)

    def sample_fg_special(self, snapshot, *, metadata=None, details=True):
        return self.fg_special.sample(snapshot, metadata=metadata, details=details)

    def sample_fg_zero(self, snapshot, *, metadata=None, details=True):
        return self.fg_zero.sample(snapshot, metadata=metadata, details=details)

    def sample_fg_recover(self, snapshot, *, metadata=None, details=True):
        return self.fg_recover.sample(snapshot, metadata=metadata, details=details)

    def sample_fg_capacity(self, snapshot, *, metadata=None, details=True):
        return self.fg_capacity.sample(snapshot, metadata=metadata, details=details)

    def sample_fg_concurrent(self, snapshot, *, metadata=None, details=True):
        return self.fg_concurrent.sample(snapshot, metadata=metadata, details=details)

    def sample_diag_reset_stale(self, snapshot, *, metadata=None, details=True):
        return self.diag_reset_stale.sample(
            snapshot, metadata=metadata, details=details
        )

    def sample_diag_duplicate(self, snapshot, *, metadata=None, details=True):
        return self.diag_duplicate.sample(
            snapshot, metadata=metadata, details=details
        )

    def sample_diag_special_side_effect(self, snapshot, *, metadata=None, details=True):
        return self.diag_special_side_effect.sample(
            snapshot, metadata=metadata, details=details
        )

    def sample_diag_unobserved_gaps(self, snapshot, *, metadata=None, details=True):
        return self.diag_unobserved_gaps.sample(
            snapshot, metadata=metadata, details=details
        )

    def sample_diag_exc_report(self, snapshot, *, metadata=None, details=True):
        return self.diag_exc_report.sample(
            snapshot, metadata=metadata, details=details
        )

    def sample_diag_capacity_open(self, snapshot, *, metadata=None, details=True):
        return self.diag_capacity_open.sample(
            snapshot, metadata=metadata, details=details
        )

    def sample(
        self,
        group_id: str,
        snapshot: Mapping[str, Any],
        *,
        metadata: Mapping[str, Any] | None = None,
        details: bool = True,
    ):
        """Sample one declared group with a transaction snapshot."""
        return self._samplers[group_id](
            snapshot, metadata=metadata, details=details
        )

    def report(self, group_id: str | None = None):
        if group_id is not None:
            return self.groups[group_id].report()
        return {name: group.report() for name, group in self.groups.items()}

    def uncovered(self, group_id: str):
        return self.groups[group_id].uncovered()

    def assert_formal_goals(self) -> None:
        for group in self.formal.values():
            group.assert_coverage(GOAL)


def build_coverage() -> StoreQueueCoverage:
    """Create a fresh coverage model instance for one run."""
    return StoreQueueCoverage()


def sample_snapshot(
    model: StoreQueueCoverage,
    group_id: str,
    snapshot: Mapping[str, Any],
    *,
    metadata: Mapping[str, Any] | None = None,
    details: bool = True,
):
    """Declared sampling entry alias used by the environment/monitor."""
    return model.sample(group_id, snapshot, metadata=metadata, details=details)


# ---------------------------------------------------------------------------
# Traceability and sampling consistency self-check (no DUT execution)
# ---------------------------------------------------------------------------

def validate_coverage_model() -> dict[str, Any]:
    """Check CK/FG association, goal, bin and sampling declarations."""
    issues: list[str] = []

    expected_groups = set(CHECKPOINT_REQUIREMENTS[ck]["group"] for ck in CHECKPOINT_REQUIREMENTS)
    if set(FORMAL_GROUPS) != expected_groups:
        issues.append(
            f"formal group set mismatch: {sorted(set(FORMAL_GROUPS) ^ expected_groups)}"
        )

    ck_seen: dict[str, int] = {ck: 0 for ck in CHECKPOINT_REQUIREMENTS}
    for group_id, defn in FORMAL_GROUPS.items():
        if defn.name != group_id:
            issues.append(f"group name mismatch: {group_id} != {defn.name}")
        if float(defn.goal) != GOAL:
            issues.append(f"{group_id}: group goal {defn.goal} != {GOAL}")
        if group_id not in GROUP_OBSERVATIONS:
            issues.append(f"{group_id}: missing observation declaration")
        if group_id not in GROUP_SAMPLING_PHASE:
            issues.append(f"{group_id}: missing sampling phase declaration")
        if SAMPLE_KEYS.get(group_id) != _point_names(defn):
            issues.append(f"{group_id}: SAMPLE_KEYS does not match point names")
        for point in defn.points:
            if float(point.goal) != GOAL:
                issues.append(f"{group_id}.{point.name}: goal {point.goal} != {GOAL}")
            if point.weight <= 0:
                issues.append(f"{group_id}.{point.name}: formal weight must be positive")
            if not point.description.startswith("[CK-"):
                issues.append(f"{group_id}.{point.name}: description missing [CK-...] prefix")
                continue
            assoc = point.description[1:].split("]", 1)[0]
            cks = [token.strip() for token in assoc.split(",") if token.strip()]
            for token in cks:
                ck_id = token.split("=", 1)[0].strip()
                if ck_id not in CHECKPOINT_REQUIREMENTS:
                    issues.append(f"{group_id}.{point.name}: unknown CK {ck_id}")
                    continue
                ck_seen[ck_id] += 1
                if CHECKPOINT_REQUIREMENTS[ck_id]["group"] != group_id:
                    issues.append(
                        f"{group_id}.{point.name}: CK {ck_id} belongs to "
                        f"{CHECKPOINT_REQUIREMENTS[ck_id]['group']}"
                    )
            if not getattr(point, "bins", None):
                issues.append(f"{group_id}.{point.name}: no bins declared")
        for cross in defn.crosses:
            if float(cross.goal) != GOAL:
                issues.append(f"{group_id}.{cross.name}: cross goal {cross.goal} != {GOAL}")
            if not cross.description.startswith("[CK-"):
                issues.append(f"{group_id}.{cross.name}: cross description missing [CK-...] prefix")

    for ck, count in ck_seen.items():
        if count == 0:
            issues.append(f"CK {ck} has no formal coverage point association")

    all_groups = set(FORMAL_GROUPS) | set(DIAGNOSTIC_GROUPS)
    if set(GROUP_SAMPLER_METHOD) != all_groups:
        issues.append(
            f"sampler method table mismatch: {sorted(set(GROUP_SAMPLER_METHOD) ^ all_groups)}"
        )
    for group_id, method_name in GROUP_SAMPLER_METHOD.items():
        if not callable(getattr(StoreQueueCoverage, method_name, None)):
            issues.append(f"{group_id}: missing sampling method {method_name}")

    for group_id, defn in DIAGNOSTIC_GROUPS.items():
        if group_id not in DIAGNOSTIC_GROUPS:
            issues.append(f"diagnostic group missing: {group_id}")
        for point in defn.points:
            if point.weight <= 0:
                issues.append(f"{group_id}.{point.name}: diagnostic weight must be positive for schema")
            if point.description.startswith("[CK-"):
                issues.append(f"{group_id}.{point.name}: diagnostic must not claim CK association")

    return {
        "ok": not issues,
        "issues": issues,
        "formal_groups": len(FORMAL_GROUPS),
        "diagnostic_groups": len(DIAGNOSTIC_GROUPS),
        "checkpoints_covered": sum(1 for count in ck_seen.values() if count > 0),
        "checkpoints_total": len(CHECKPOINT_REQUIREMENTS),
        "sampling_entry": SAMPLING_ENTRY,
        "sampling_entries": len(GROUP_SAMPLER_METHOD),
    }
