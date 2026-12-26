"""Functional coverage definitions and sampling entry points for the Bitmap DUT.

The model is organized by the active requirements (FC-*) and checkpoints (CK-*)
declared in ``ut_project/docs/spec/design/Bitmap.md`` and
``ut_project/docs/spec/verification/Bitmap.md``.  Each formal cover group owns
one checkpoint family and every point/cross ``description`` starts with the
``[CK-...]`` literal that ties it back to the specification.

Traceability summary (group -> requirement / checkpoint):

* enq      -> FC-ENQ      / CK-ENQ      : entry allocation, full-slot and overlap edges
* qaddr    -> FC-QADDR    / CK-QADDR    : Q construction, address formula, tag paths
* pmp      -> FC-PMP      / CK-PMP      : protection decision and shared entry skip
* cacheq   -> FC-CACHEQ   / CK-CACHEQ   : cache request priority/response handling
* memread  -> FC-MEMREAD  / CK-MEMREAD  : round-robin, mask, sharing, flush history
* memdata  -> FC-MEMDATA  / CK-MEMDATA  : full-ID match and word/byte/bit extraction
* bypass   -> FC-BYPASS   / CK-BYPASS   : return bypass, grant bind, existing waiter
* result   -> FC-RESULT   / CK-RESULT   : lowest-slot result delivery and withdraw
* wait     -> FC-WAIT     / CK-WAIT     : request/response/wake backpressure and reselect
* wake     -> FC-WAKE     / CK-WAKE     : wake eligibility, fields, stall, flush/reset
* fill     -> FC-FILL     / CK-FILL     : refill suppression sources and repeat/wake block
* flush    -> FC-FLUSH    / CK-FLUSH    : five refresh sources, gating, clear and priority
* reset    -> FC-RESET    / CK-RESET    : asynchronous reset outputs, clear and release

FC-SIDEBAND / CK-SIDEBAND remain ``open`` (consumer enable/dedup contract is not
provided) and FC-FLUSH-PMP / CK-FLUSH-PMP remain ``inferred`` (refresh-cycle pmp
address update is only derived from RTL).  They have no planned behavior-matrix
units, so this model intentionally declares no formal bins for them rather than
requiring unconfirmed behavior to be hit.

Sampling contract
-----------------

The formal groups use manual transaction-level sampling (see
``guide_doc/ut_coverage.md``): the environment monitor merges the raw pin
snapshot with its independent slot/group model and invokes the declared
``BitmapCoverageCollector.sample_*`` entry point at the documented edge.  One
observation belongs to exactly one sampling method per group.  Missing fields
are never silently skipped: each method builds the complete record for its
group.  These definitions are only the model and the sampling interface; they
do not claim that any bin has been observed or compared in simulation.
"""

from __future__ import annotations

from typing import Any, Iterable, Mapping

from toffee import Bin, CoverGroupDef, CoverPointDef, CrossDef, Iff


# ---------------------------------------------------------------------------
# FG-API / FC-ENQ / CK-ENQ
# ---------------------------------------------------------------------------

ENQ_DEF = CoverGroupDef(
    "FC-ENQ",
    (
        CoverPointDef(
            "enq_event",
            {
                "accept_empty": Bin.values("accept_empty"),
                "accept_partial": Bin.values("accept_partial"),
                "accept_after_full_release": Bin.values("accept_after_full_release"),
                "accept_overlap_resp": Bin.values("accept_overlap_resp"),
                "full_hold": Bin.values("full_hold"),
                "full_hold_with_resp_fire": Bin.values("full_hold_with_resp_fire"),
            },
            iff=Iff.equals("event", "req_activity"),
            description=(
                "[CK-ENQ] 入口握手/满槽等待事件分类：分配阶段、满槽同沿消费、"
                "释放后接受与同拍收发；计数来源：实际激励与独立槽占用模型"
            ),
        ),
        CoverPointDef(
            "enq_slot",
            {
                "slot0": Bin.values(0),
                "slot1_6": Bin.range(1, 6),
                "slot7": Bin.values(7),
            },
            iff=Iff.equals("accepted", 1),
            description=(
                "[CK-ENQ] 入口接受时由独立最低空槽模型预测并观测到的物理槽号边界；"
                "计数来源：入口握手与独立槽分配模型"
            ),
        ),
    ),
    description="[CK-ENQ] / FC-ENQ 入口分配与满槽边界功能覆盖。",
)


# ---------------------------------------------------------------------------
# FG-API / FC-QADDR / CK-QADDR
# ---------------------------------------------------------------------------

QADDR_DEF = CoverGroupDef(
    "FC-QADDR",
    (
        CoverPointDef(
            "qaddr_level",
            {
                "level0": Bin.values(0),
                "level1": Bin.values(1),
                "level2": Bin.values(2),
                "level3": Bin.values(3),
            },
            iff=Iff.equals("event", "accept"),
            description="[CK-QADDR] 入口握手请求层级 0/1/2/3；计数来源：实际接受的入口请求字段",
        ),
        CoverPointDef(
            "qaddr_n",
            {
                "n0": Bin.values(0),
                "n1": Bin.values(1),
            },
            iff=Iff.equals("event", "accept"),
            description="[CK-QADDR] 入口握手 n 位 0/1；计数来源：实际接受的入口请求字段",
        ),
        CoverPointDef(
            "qaddr_replacement",
            {
                "zero": Bin.values("zero"),
                "nonzero": Bin.values("nonzero"),
                "not_applicable": Bin.ignore(Bin.values("not_applicable")),
            },
            iff=Iff.equals("event", "accept"),
            description=(
                "[CK-QADDR] 生效替换掩码（level0+n1 低 4 位、level1/2/3 低 9/18/27 位）"
                "下的 vpn 低位零/非零边界；计数来源：实际接受请求的 vpn/level/n"
            ),
        ),
        CoverPointDef(
            "qaddr_base_low42",
            {
                "zero": Bin.values(0),
                "nonzero": Bin.values(1),
            },
            iff=Iff.equals("event", "accept"),
            description="[CK-QADDR] 入口握手当拍基址低 42 位零/非零样本；计数来源：实际 io_csr_mbmc_BMA",
        ),
        CoverPointDef(
            "qaddr_base_high",
            {
                "zero": Bin.values(0),
                "nonzero": Bin.values(1),
            },
            iff=Iff.equals("event", "accept"),
            description="[CK-QADDR] 入口握手当拍基址位 42+ 非零裁剪样本；计数来源：实际 io_csr_mbmc_BMA",
        ),
        CoverPointDef(
            "qaddr_entry_binding",
            {
                "independent": Bin.values("independent"),
                "shared": Bin.values("shared"),
            },
            iff=Iff.equals("event", "accept"),
            description=(
                "[CK-QADDR] 独立与共享/旁路入口均更新保护地址；"
                "计数来源：独立槽/共享组模型对入口的归类"
            ),
        ),
        CoverPointDef(
            "qaddr_tag_path",
            {
                "cache_req": Bin.values("cache_req"),
                "wake": Bin.values("wake"),
                "refill": Bin.values("refill"),
            },
            iff=Iff.equals("event", "tag"),
            description=(
                "[CK-QADDR] 预测 Q 在缓存请求 tag、唤醒 tag 与回填 tag 路径上实际观察；"
                "计数来源：DUT 实测事务快照"
            ),
        ),
    ),
    crosses=(
        CrossDef(
            "qaddr_level_x_n",
            ("qaddr_level", "qaddr_n"),
            iff=Iff.equals("event", "accept"),
            description=(
                "[CK-QADDR] 层级与 n 的 8 种组合，核对 level0+n=1 替换低 4 位与"
                "非零层级 n 不改变 Q；计数来源：实际接受请求字段"
            ),
        ),
    ),
    description="[CK-QADDR] / FC-QADDR 页号拼接、保护地址公式与 Q 传递功能覆盖。",
)


# ---------------------------------------------------------------------------
# FG-API / FC-PMP / CK-PMP
# ---------------------------------------------------------------------------

PMP_DEF = CoverGroupDef(
    "FC-PMP",
    (
        CoverPointDef(
            "pmp_decision",
            {
                "ld_only": Bin.values("ld_only"),
                "mmio_only": Bin.values("mmio_only"),
                "both": Bin.values("both"),
                "pass": Bin.values("pass"),
            },
            iff=Iff.equals("event", "decision"),
            description=(
                "[CK-PMP] 独立请求入口后一拍保护裁决 ld/mmio 四组合；"
                "计数来源：保护端实际激励与独立槽模型"
            ),
        ),
        CoverPointDef(
            "pmp_entry_class",
            {
                "independent": Bin.values("independent"),
                "shared_existing": Bin.values("shared_existing"),
                "shared_grant": Bin.values("shared_grant"),
                "bypass_return": Bin.values("bypass_return"),
            },
            iff=Iff.equals("event", "entry"),
            description=(
                "[CK-PMP] 共享/同拍授权/返回旁路入口不采保护裁决的入口类别；"
                "计数来源：独立共享组模型对入口的归类"
            ),
        ),
    ),
    description="[CK-PMP] / FC-PMP 保护裁决与共享入口跳过保护的功能覆盖。",
)


# ---------------------------------------------------------------------------
# FG-CORE / FC-CACHEQ / CK-CACHEQ
# ---------------------------------------------------------------------------

CACHEQ_DEF = CoverGroupDef(
    "FC-CACHEQ",
    (
        CoverPointDef(
            "cacheq_req_event",
            {
                "handshake": Bin.values("handshake"),
                "handshake_after_stall": Bin.values("handshake_after_stall"),
                "stalled": Bin.values("stalled"),
                "reselect_lower": Bin.values("reselect_lower"),
            },
            iff=Iff.equals("event", "cache_req"),
            description=(
                "[CK-CACHEQ] 缓存请求握手、受阻保持与低号候选抢先重算事件；"
                "计数来源：逐拍 io_cache_req_valid/ready/order 与独立最低槽优先级模型"
            ),
        ),
        CoverPointDef(
            "cacheq_req_slot",
            {
                "slot0": Bin.values(0),
                "slot1_6": Bin.range(1, 6),
                "slot7": Bin.values(7),
            },
            iff=Iff.equals("event", "cache_req"),
            description=(
                "[CK-CACHEQ] 缓存请求输出槽号（order 零扩展）边界与中间值；"
                "计数来源：DUT 实测 io_cache_req_bits_order"
            ),
        ),
        CoverPointDef(
            "cacheq_resp_class",
            {
                "match_hit": Bin.values("match_hit"),
                "match_miss": Bin.values("match_miss"),
                "mismatch_order": Bin.values("mismatch_order"),
            },
            iff=Iff.equals("event", "cache_resp"),
            description=(
                "[CK-CACHEQ] 缓存返回按完整 8 位 order 匹配的命中、缺失与不匹配返回；"
                "计数来源：DUT 实测 io_cache_resp_* 与独立等待槽集合模型"
            ),
        ),
        CoverPointDef(
            "cacheq_hit_bit",
            {
                "bit0": Bin.values(0),
                "bits1_6": Bin.range(1, 6),
                "bit7": Bin.values(7),
            },
            iff=Iff.equals("hit_sel_valid", 1),
            description=(
                "[CK-CACHEQ] 匹配命中时按 Q[2:0] 选取 cf 的位边界与中间值；"
                "计数来源：独立槽 Q 与 DUT 命中返回"
            ),
        ),
        CoverPointDef(
            "cacheq_hit_priority",
            {
                "hit_no_bypass_return": Bin.values(0),
                "hit_with_bypass_return": Bin.values(1),
            },
            iff=Iff.equals("hit_sel_valid", 1),
            description=(
                "[CK-CACHEQ] 命中同拍是否存在同组存储返回旁路条件；"
                "计数来源：独立等待槽/组键模型与逐拍 io_mem_resp_valid"
            ),
        ),
        CoverPointDef(
            "cacheq_resp_ready",
            {
                "ready_when_waiting": Bin.values(1),
            },
            iff=Iff.equals("event", "cache_ready_watch"),
            description=(
                "[CK-CACHEQ] 存在未答缓存查询且无刷新时 DUT 实测 io_cache_resp_ready；"
                "计数来源：DUT 实测就绪电平"
            ),
        ),
    ),
    description="[CK-CACHEQ] / FC-CACHEQ 缓存查询优先级、匹配与命中选择功能覆盖。",
)


# ---------------------------------------------------------------------------
# FG-CORE / FC-MEMREAD / CK-MEMREAD
# ---------------------------------------------------------------------------

MEMREAD_DEF = CoverGroupDef(
    "FC-MEMREAD",
    (
        CoverPointDef(
            "memread_event",
            {
                "handshake": Bin.values("handshake"),
                "stalled_ready0": Bin.values("stalled_ready0"),
                "mask_change_reselect": Bin.values("mask_change_reselect"),
                "all_masked_wait": Bin.values("all_masked_wait"),
                "flush_gated_grant": Bin.values("flush_gated_grant"),
            },
            description=(
                "[CK-MEMREAD] 存储读握手、受阻、掩码重选、全屏蔽等待与刷新当拍屏蔽事件；"
                "计数来源：逐拍 io_mem_req_valid/ready/mask 与独立轮询模型"
            ),
        ),
        CoverPointDef(
            "memread_mask_class",
            {
                "none": Bin.values("none"),
                "single": Bin.values("single"),
                "partial": Bin.values("partial"),
                "all": Bin.values("all"),
            },
            description=(
                "[CK-MEMREAD] 活动拍 8 位掩码分布（无屏蔽/单屏蔽/部分/全屏蔽）；"
                "计数来源：DUT 实测 io_mem_req_mask_0..7"
            ),
        ),
        CoverPointDef(
            "memread_slot",
            {
                "slot0": Bin.values(0),
                "slot1_6": Bin.range(1, 6),
                "slot7": Bin.values(7),
            },
            iff=Iff.equals("event", "handshake"),
            description=(
                "[CK-MEMREAD] 读握手时由 io_mem_req_bits_id 反推的获选槽号边界；"
                "计数来源：DUT 实测请求 ID 与独立轮询模型"
            ),
        ),
        CoverPointDef(
            "memread_rr_history",
            {
                "history0": Bin.values(0),
                "history1_6": Bin.range(1, 6),
                "history7": Bin.values(7),
            },
            iff=Iff.equals("event", "handshake"),
            description=(
                "[CK-MEMREAD] 读握手前的轮询历史槽号边界（复位初值 0 与回绕）；"
                "计数来源：独立轮询历史模型"
            ),
        ),
        CoverPointDef(
            "memread_rr_step",
            {
                "advance": Bin.values("advance"),
                "wrap": Bin.values("wrap"),
            },
            iff=Iff.equals("event", "handshake"),
            description=(
                "[CK-MEMREAD] 读握手相对上次授权的前进/回绕方向；"
                "计数来源：独立轮询历史模型与实测请求 ID"
            ),
        ),
        CoverPointDef(
            "memread_bound_slots",
            {
                "one": Bin.values(1),
                "multiple": Bin.range(2, 8),
            },
            iff=Iff.equals("event", "handshake"),
            description=(
                "[CK-MEMREAD] 一次读握手绑定同组单个或多个待发/在途槽；"
                "计数来源：独立 Q[35:5] 分组模型"
            ),
        ),
        CoverPointDef(
            "memread_base_live",
            {
                "stable": Bin.values("stable"),
                "changed": Bin.values("changed"),
            },
            iff=Iff.equals("event", "handshake"),
            description=(
                "[CK-MEMREAD] 读握手当拍基址相对入口握手是否发生变化（变址试验）；"
                "计数来源：入口与读握手两处 io_csr_mbmc_BMA"
            ),
        ),
    ),
    description="[CK-MEMREAD] / FC-MEMREAD 共享读仲裁、掩码、分组与地址重算功能覆盖。",
)


# ---------------------------------------------------------------------------
# FG-CORE / FC-MEMDATA / CK-MEMDATA
# ---------------------------------------------------------------------------

MEMDATA_DEF = CoverGroupDef(
    "FC-MEMDATA",
    (
        CoverPointDef(
            "memdata_id_match",
            {
                "exact_match": Bin.values("exact_match"),
                "low_alias_only": Bin.values("low_alias_only"),
                "unmatched": Bin.values("unmatched"),
            },
            iff=Iff.equals("event", "mem_resp"),
            description=(
                "[CK-MEMDATA] 存储返回完整 4 位 ID 精确匹配、低位别名与未匹配分类；"
                "计数来源：DUT 实测 io_mem_resp_bits_id 与独立等待关联号模型"
            ),
        ),
        CoverPointDef(
            "memdata_word",
            {
                "word0": Bin.values(0),
                "word1_6": Bin.range(1, 6),
                "word7": Bin.values(7),
            },
            iff=Iff.equals("extract_valid", 1),
            description=(
                "[CK-MEMDATA] 匹配返回槽按 Q[8:6] 选取 512 位行中 64 位字的边界；"
                "计数来源：独立槽 Q 与 DUT 返回"
            ),
        ),
        CoverPointDef(
            "memdata_byte",
            {
                "byte0": Bin.values(0),
                "byte1_6": Bin.range(1, 6),
                "byte7": Bin.values(7),
            },
            iff=Iff.equals("extract_valid", 1),
            description=(
                "[CK-MEMDATA] 匹配返回槽按 Q[5:3] 选取字节 cfs 的首尾与中间边界；"
                "计数来源：独立槽 Q 与 DUT 返回"
            ),
        ),
        CoverPointDef(
            "memdata_bit",
            {
                "bit0": Bin.values(0),
                "bits1_6": Bin.range(1, 6),
                "bit7": Bin.values(7),
                "bit8": Bin.values(8),
                "bits9_62": Bin.range(9, 62),
                "bit63": Bin.values(63),
            },
            iff=Iff.equals("extract_valid", 1),
            description=(
                "[CK-MEMDATA] 匹配返回槽按 Q[5:0] 选取字内位的 0/7/8/63 边界与中间值；"
                "计数来源：独立槽 Q 与 DUT 返回"
            ),
        ),
        CoverPointDef(
            "memdata_bound_slots",
            {
                "one": Bin.values(1),
                "multiple": Bin.range(2, 8),
            },
            iff=Iff.equals("extract_valid", 1),
            description=(
                "[CK-MEMDATA] 一次匹配返回更新同组单槽或多槽并按各自 Q 提取；"
                "计数来源：独立 Q[35:5] 分组模型"
            ),
        ),
    ),
    description="[CK-MEMDATA] / FC-MEMDATA 完整 ID 匹配与字/字节/位提取功能覆盖。",
)


# ---------------------------------------------------------------------------
# FG-CORE / FC-BYPASS / CK-BYPASS
# ---------------------------------------------------------------------------

BYPASS_DEF = CoverGroupDef(
    "FC-BYPASS",
    (
        CoverPointDef(
            "bypass_binding",
            {
                "independent": Bin.values("independent"),
                "bypass_return_entry": Bin.values("bypass_return_entry"),
                "bypass_return_miss": Bin.values("bypass_return_miss"),
                "bypass_cross_group": Bin.values("bypass_cross_group"),
                "grant_same_cycle": Bin.values("grant_same_cycle"),
                "existing_waiter": Bin.values("existing_waiter"),
            },
            iff=Iff.equals("event", "share_eval"),
            description=(
                "[CK-BYPASS] 新入口/缓存缺失评估共享时的绑定类别：独立、同拍返回旁路、"
                "跨组对照、同拍读授权与既有等待者；计数来源：独立共享组绑定模型与逐拍同拍事件"
            ),
        ),
    ),
    description="[CK-BYPASS] / FC-BYPASS 返回旁路与共享读绑定来源功能覆盖。",
)


# ---------------------------------------------------------------------------
# FG-CORE / FC-RESULT / CK-RESULT
# ---------------------------------------------------------------------------

RESULT_DEF = CoverGroupDef(
    "FC-RESULT",
    (
        CoverPointDef(
            "result_event",
            {
                "handshake": Bin.values("handshake"),
                "stalled": Bin.values("stalled"),
                "replace_lower": Bin.values("replace_lower"),
                "withdraw_wake": Bin.values("withdraw_wake"),
            },
            iff=Iff.equals("event", "result_activity"),
            description=(
                "[CK-RESULT] 结果展示握手、等待、低号结果替换与 wake 受阻撤下事件；"
                "计数来源：逐拍 io_resp_valid/ready/字段与独立最低槽展示模型"
            ),
        ),
        CoverPointDef(
            "result_slot",
            {
                "slot0": Bin.values(0),
                "slot1_6": Bin.range(1, 6),
                "slot7": Bin.values(7),
            },
            iff=Iff.equals("result_present", 1),
            description=(
                "[CK-RESULT] 当前展示槽号边界与中间值；"
                "计数来源：独立最低号结果模型与 DUT 结果展示快照"
            ),
        ),
        CoverPointDef(
            "result_pending",
            {
                "one": Bin.values(1),
                "multiple": Bin.range(2, 8),
            },
            iff=Iff.equals("result_present", 1),
            description=(
                "[CK-RESULT] 存在单个或多个已就绪结果时的最低槽展示；"
                "计数来源：独立槽结果就绪模型"
            ),
        ),
    ),
    description="[CK-RESULT] / FC-RESULT 最低槽结果展示、握手释放与撤下功能覆盖。",
)


# ---------------------------------------------------------------------------
# FG-CORE / FC-WAIT / CK-WAIT
# ---------------------------------------------------------------------------

WAIT_DEF = CoverGroupDef(
    "FC-WAIT",
    (
        CoverPointDef(
            "wait_event",
            {
                "cache_req_stalled": Bin.values("cache_req_stalled"),
                "cache_req_reselect": Bin.values("cache_req_reselect"),
                "mem_req_stalled": Bin.values("mem_req_stalled"),
                "mem_req_mask_reselect": Bin.values("mem_req_mask_reselect"),
                "resp_stalled": Bin.values("resp_stalled"),
                "resp_reselect_lower": Bin.values("resp_reselect_lower"),
                "wake_blocked_suppress": Bin.values("wake_blocked_suppress"),
                "wake_blocked_resume": Bin.values("wake_blocked_resume"),
                "all_masked_wait": Bin.values("all_masked_wait"),
                "full_slot_wait": Bin.values("full_slot_wait"),
            },
            description=(
                "[CK-WAIT] 各通道受阻、重选、wake 抑制恢复、全屏蔽与满槽等待事件；"
                "计数来源：逐拍各通道 valid/ready/mask 与独立逐拍候选模型"
            ),
        ),
        CoverPointDef(
            "wait_persistence",
            {
                "one_cycle": Bin.values("one_cycle"),
                "multi_cycle": Bin.values("multi_cycle"),
                "not_stalled": Bin.ignore(Bin.values("none")),
            },
            description=(
                "[CK-WAIT] 受阻等待长度类别（一拍与多拍）；"
                "计数来源：独立逐拍观察对连续受阻拍的计数"
            ),
        ),
    ),
    description="[CK-WAIT] / FC-WAIT 背压、重选与等待长度功能覆盖。",
)


# ---------------------------------------------------------------------------
# FG-SIDEBAND / FC-WAKE / CK-WAKE
# ---------------------------------------------------------------------------

WAKE_DEF = CoverGroupDef(
    "FC-WAKE",
    (
        CoverPointDef(
            "wake_eligibility",
            {
                "eligible": Bin.values("eligible"),
                "level_only": Bin.values("level_only"),
                "bypass_only": Bin.values("bypass_only"),
                "n_only": Bin.values("n_only"),
                "multi": Bin.values("multi"),
            },
            iff=Iff.equals("event", "display"),
            description=(
                "[CK-WAKE] 被展示槽保存字段的唤醒资格分类：合格、单条件不合格与多条件不合格；"
                "计数来源：独立保存字段模型"
            ),
        ),
        CoverPointDef(
            "wake_level",
            {
                "level0": Bin.values(0),
                "level1": Bin.values(1),
                "level2": Bin.values(2),
                "level3": Bin.values(3),
            },
            iff=Iff.equals("event", "display"),
            description="[CK-WAKE] 被展示槽保存的请求层级 0/1/2/3；计数来源：独立保存字段模型",
        ),
        CoverPointDef(
            "wake_bypassed",
            {
                "not_bypassed": Bin.values(0),
                "bypassed": Bin.values(1),
            },
            iff=Iff.equals("event", "display"),
            description="[CK-WAKE] 被展示槽保存的 hptw_bypassed 0/1；计数来源：独立保存字段模型",
        ),
        CoverPointDef(
            "wake_n",
            {
                "n0": Bin.values(0),
                "n1": Bin.values(1),
            },
            iff=Iff.equals("event", "display"),
            description="[CK-WAKE] 被展示槽保存的 n 0/1；计数来源：独立保存字段模型",
        ),
        CoverPointDef(
            "wake_cf",
            {
                "cf0": Bin.values(0),
                "cf1": Bin.values(1),
            },
            iff=Iff.equals("wake_cf_valid", 1),
            description=(
                "[CK-WAKE] 有效唤醒展开展示时的结果位 cf 0/1（对应 check_success 取反）；"
                "计数来源：DUT 实测 io_resp_bits_cf 与 io_wakeup_bits_check_success"
            ),
        ),
        CoverPointDef(
            "wake_event",
            {
                "direct_ready": Bin.values("direct_ready"),
                "direct_stall": Bin.values("direct_stall"),
                "held_multi_cycle": Bin.values("held_multi_cycle"),
                "resume_after_handshake": Bin.values("resume_after_handshake"),
                "ineligible_no_wake": Bin.values("ineligible_no_wake"),
                "flush_held": Bin.values("flush_held"),
                "reset_cleared": Bin.values("reset_cleared"),
            },
            description=(
                "[CK-WAKE] 唤醒直通握手、首次受阻、受阻保持、恢复、非资格无唤醒、"
                "刷新保留与复位清除事件；计数来源：逐拍 io_wakeup_valid/ready/字段与独立受阻模型"
            ),
        ),
    ),
    description="[CK-WAKE] / FC-WAKE 唤醒资格、字段、受阻锁存与恢复功能覆盖。",
)


# ---------------------------------------------------------------------------
# FG-SIDEBAND / FC-FILL / CK-FILL
# ---------------------------------------------------------------------------

FILL_DEF = CoverGroupDef(
    "FC-FILL",
    (
        CoverPointDef(
            "fill_source",
            {
                "cache_hit": Bin.values("cache_hit"),
                "independent_miss": Bin.values("independent_miss"),
                "early_shared_entry": Bin.values("early_shared_entry"),
                "grant_merged": Bin.values("grant_merged"),
                "bypass_return_entry": Bin.values("bypass_return_entry"),
                "bypass_return_miss": Bin.values("bypass_return_miss"),
                "deferred_merge_miss": Bin.values("deferred_merge_miss"),
                "pmp_fault": Bin.values("pmp_fault"),
            },
            description=(
                "[CK-FILL] 结果来源类别：命中、独立缺失、早期共享入口、同拍授权合并、"
                "入口/缺失返回旁路、读握手才合并的独立缺失与保护故障；"
                "计数来源：独立槽结果来源与抑制标记模型"
            ),
        ),
        CoverPointDef(
            "fill_event",
            {
                "shown_with_fill": Bin.values("shown_with_fill"),
                "shown_suppressed": Bin.values("shown_suppressed"),
                "repeated_while_waiting": Bin.values("repeated_while_waiting"),
                "suppressed_by_wake_stall": Bin.values("suppressed_by_wake_stall"),
            },
            description=(
                "[CK-FILL] 回填实测行为：展示时有效、被抑制、等待消费期间逐拍重复与"
                "wake 受阻期间抑制；计数来源：DUT 实测 io_refill_valid/tag/data"
            ),
        ),
    ),
    crosses=(
        CrossDef(
            "fill_source_x_event",
            ("fill_source", "fill_event"),
            include=(
                ("cache_hit", "shown_suppressed"),
                ("independent_miss", "shown_with_fill"),
                ("early_shared_entry", "shown_suppressed"),
                ("grant_merged", "shown_suppressed"),
                ("bypass_return_entry", "shown_suppressed"),
                ("bypass_return_miss", "shown_suppressed"),
                ("deferred_merge_miss", "shown_with_fill"),
                ("pmp_fault", "shown_with_fill"),
                ("independent_miss", "repeated_while_waiting"),
                ("independent_miss", "suppressed_by_wake_stall"),
            ),
            description=(
                "[CK-FILL] 合法来源类别与预期回填行为的组合覆盖（抑制项无回填、"
                "独立缺失/故障各自回填、重复与 wake 抑制）；计数来源：独立来源/标记模型与 DUT 实测事件"
            ),
        ),
    ),
    description="[CK-FILL] / FC-FILL 回填抑制来源、重复与阻塞功能覆盖。",
)


# ---------------------------------------------------------------------------
# FG-RECOVERY / FC-FLUSH / CK-FLUSH
# ---------------------------------------------------------------------------

FLUSH_DEF = CoverGroupDef(
    "FC-FLUSH",
    (
        CoverPointDef(
            "flush_source",
            {
                "sfence": Bin.values("sfence"),
                "satp": Bin.values("satp"),
                "vsatp": Bin.values("vsatp"),
                "hgatp": Bin.values("hgatp"),
                "priv_virt": Bin.values("priv_virt"),
                "multi": Bin.values("multi"),
                "none": Bin.values("none"),
            },
            description=(
                "[CK-FLUSH] 五种刷新源单源有效、多源同拍与全源无效对照；"
                "计数来源：DUT 实测 io_sfence_valid/io_csr_* 控制输入"
            ),
        ),
        CoverPointDef(
            "flush_event",
            {
                "gate_cache_req": Bin.values("gate_cache_req"),
                "gate_mem_req": Bin.values("gate_mem_req"),
                "gate_cache_resp_ready": Bin.values("gate_cache_resp_ready"),
                "nongate_paths_active": Bin.values("nongate_paths_active"),
                "clear_slots_after": Bin.values("clear_slots_after"),
                "wake_preserved": Bin.values("wake_preserved"),
                "pmpreg_preserved": Bin.values("pmpreg_preserved"),
                "priority_entry_handshake": Bin.values("priority_entry_handshake"),
                "no_source_control": Bin.values("no_source_control"),
                "watch": Bin.ignore(Bin.values("watch")),
            },
            description=(
                "[CK-FLUSH] 刷新当拍门控、非门控通道、沿后清槽、唤醒与保护地址保留、"
                "同沿清槽优先级及无源对照事件；计数来源：逐拍 DUT 输出与独立刷新模型"
            ),
        ),
    ),
    description="[CK-FLUSH] / FC-FLUSH 刷新源、门控、清槽与保留语义功能覆盖。",
)


# ---------------------------------------------------------------------------
# FG-RECOVERY / FC-RESET / CK-RESET
# ---------------------------------------------------------------------------

RESET_DEF = CoverGroupDef(
    "FC-RESET",
    (
        CoverPointDef(
            "reset_event",
            {
                "assert_idle": Bin.values("assert_idle"),
                "assert_inflight": Bin.values("assert_inflight"),
                "hold_outputs_checked": Bin.values("hold_outputs_checked"),
                "release_first_accept": Bin.values("release_first_accept"),
                "release_normal_complete": Bin.values("release_normal_complete"),
                "post_reset_rr_initial": Bin.values("post_reset_rr_initial"),
                "wake_cleared": Bin.values("wake_cleared"),
                "old_slot_absent": Bin.values("old_slot_absent"),
            },
            description=(
                "[CK-RESET] 空闲/在途异步复位、复位电平观察、释放后首笔接受与正常完成、"
                "轮询历史复位、唤醒清除与旧槽不出现事件；"
                "计数来源：逐拍复位/端口快照与独立复位参考模型"
            ),
        ),
    ),
    description="[CK-RESET] / FC-RESET 异步复位可见边界与释放恢复功能覆盖。",
)


# ---------------------------------------------------------------------------
# Group registry and sampling entry points
# ---------------------------------------------------------------------------

FORMAL_DEFINITIONS: Mapping[str, CoverGroupDef] = {
    "enq": ENQ_DEF,
    "qaddr": QADDR_DEF,
    "pmp": PMP_DEF,
    "cacheq": CACHEQ_DEF,
    "memread": MEMREAD_DEF,
    "memdata": MEMDATA_DEF,
    "bypass": BYPASS_DEF,
    "result": RESULT_DEF,
    "wait": WAIT_DEF,
    "wake": WAKE_DEF,
    "fill": FILL_DEF,
    "flush": FLUSH_DEF,
    "reset": RESET_DEF,
}

# instance suffix -> (group key, checkpoint id, declared sampling method, edge)
SAMPLING_CONTRACT: Mapping[str, tuple[str, str, str, str]] = {
    "bitmap.enq": (
        "enq",
        "CK-ENQ",
        "BitmapCoverageCollector.sample_enq",
        "every rising edge with io_req_valid=1 (accepted or blocked)",
    ),
    "bitmap.qaddr": (
        "qaddr",
        "CK-QADDR",
        "BitmapCoverageCollector.sample_qaddr_accept / sample_qaddr_tag",
        "io_req handshake (+1 edge pmp addr) and cache_req/wake/refill observation edges",
    ),
    "bitmap.pmp": (
        "pmp",
        "CK-PMP",
        "BitmapCoverageCollector.sample_pmp_entry / sample_pmp_decision",
        "entry handshake and the following protection-decision edge",
    ),
    "bitmap.cacheq": (
        "cacheq",
        "CK-CACHEQ",
        "BitmapCoverageCollector.sample_cacheq_request / sample_cacheq_response / sample_cacheq_ready",
        "cache request valid/ready edges, cache response handshake, and waiting-query ready watch",
    ),
    "bitmap.memread": (
        "memread",
        "CK-MEMREAD",
        "BitmapCoverageCollector.sample_memread",
        "each active mem-read cycle (handshake, stall, mask reselect, all-masked wait, flush gate)",
    ),
    "bitmap.memdata": (
        "memdata",
        "CK-MEMDATA",
        "BitmapCoverageCollector.sample_memdata_return",
        "each io_mem_resp_valid edge",
    ),
    "bitmap.bypass": (
        "bypass",
        "CK-BYPASS",
        "BitmapCoverageCollector.sample_bypass_eval",
        "new entry handshake or cache miss return evaluation edge",
    ),
    "bitmap.result": (
        "result",
        "CK-RESULT",
        "BitmapCoverageCollector.sample_result",
        "each rising edge with a ready result (display, handshake, replace or wake withdraw)",
    ),
    "bitmap.wait": (
        "wait",
        "CK-WAIT",
        "BitmapCoverageCollector.sample_wait",
        "each backpressure/reselect/wake-block/all-mask/full-slot wait event",
    ),
    "bitmap.wake": (
        "wake",
        "CK-WAKE",
        "BitmapCoverageCollector.sample_wake_display / sample_wake_event",
        "result display/held wake edges plus flush/resume/reset wake events",
    ),
    "bitmap.fill": (
        "fill",
        "CK-FILL",
        "BitmapCoverageCollector.sample_fill",
        "each result display cycle and wake-stall/repeat fill observation cycle",
    ),
    "bitmap.flush": (
        "flush",
        "CK-FLUSH",
        "BitmapCoverageCollector.sample_flush",
        "flush-active cycles, post-flush clear check and no-source control watches",
    ),
    "bitmap.reset": (
        "reset",
        "CK-RESET",
        "BitmapCoverageCollector.sample_reset",
        "reset assertion, hold, release and post-reset first transaction edges",
    ),
}

_FLUSH_SOURCE_NAMES = ("sfence", "satp", "vsatp", "hgatp", "priv_virt")


def create_coverage_groups(instance_prefix: str = "bitmap") -> dict[str, Any]:
    """Instantiate a fresh set of formal cover groups for one run/test."""
    return {
        key: definition.instantiate(f"{instance_prefix}.{key}")
        for key, definition in FORMAL_DEFINITIONS.items()
    }


class BitmapCoverageCollector:
    """Owns fresh formal groups and all declared transaction-level sampling entries.

    The collector is intentionally the only place that calls ``sample()`` on
    each formal group, so the group instance, the sampling method and the
    checkpoint association stay in one to one correspondence.
    """

    def __init__(self, instance_prefix: str = "bitmap") -> None:
        self.instance_prefix = instance_prefix
        self.groups = create_coverage_groups(instance_prefix)
        self.enq = self.groups["enq"]
        self.qaddr = self.groups["qaddr"]
        self.pmp = self.groups["pmp"]
        self.cacheq = self.groups["cacheq"]
        self.memread = self.groups["memread"]
        self.memdata = self.groups["memdata"]
        self.bypass = self.groups["bypass"]
        self.result = self.groups["result"]
        self.wait = self.groups["wait"]
        self.wake = self.groups["wake"]
        self.fill = self.groups["fill"]
        self.flush = self.groups["flush"]
        self.reset = self.groups["reset"]

    # -- FC-ENQ / CK-ENQ ---------------------------------------------------

    def sample_enq(
        self,
        *,
        req_valid: bool,
        req_ready: bool,
        occupancy_before: int,
        resp_fire: bool,
        slot: int = -1,
        after_full_release: bool = False,
    ) -> bool:
        """Sample CK-ENQ on an edge where io_req_valid=1.

        ``occupancy_before`` is the independent slot-model occupancy before the
        rising edge; ``resp_fire`` is io_resp_valid && io_resp_ready on the
        same edge; ``after_full_release`` marks acceptance of a held request on
        the edge immediately after a full-slot result handshake freed a slot.
        """
        if not req_valid:
            return False
        accepted = bool(req_ready)
        if accepted:
            if occupancy_before >= 8:
                event = "unexpected_accept"
            elif after_full_release:
                event = "accept_after_full_release"
            elif resp_fire:
                event = "accept_overlap_resp"
            elif occupancy_before == 0:
                event = "accept_empty"
            else:
                event = "accept_partial"
        elif occupancy_before == 8:
            event = "full_hold_with_resp_fire" if resp_fire else "full_hold"
        else:
            event = "unexpected_blocked"
        self.enq.sample(
            {
                "event": "req_activity",
                "accepted": int(accepted),
                "enq_event": event,
                "enq_slot": int(slot) if accepted else -1,
            }
        )
        return True

    # -- FC-QADDR / CK-QADDR -----------------------------------------------

    def sample_qaddr_accept(
        self,
        *,
        level: int,
        n: int,
        vpn: int,
        base: int,
        entry_binding: str = "independent",
    ) -> bool:
        """Sample CK-QADDR for an accepted entry using its captured inputs."""
        if level == 0 and n == 0:
            replacement = "not_applicable"
        else:
            width = 9 if level == 1 else 18 if level == 2 else 27 if level == 3 else 4
            replacement = "nonzero" if (int(vpn) & ((1 << width) - 1)) else "zero"
        binding = "shared" if entry_binding != "independent" else "independent"
        self.qaddr.sample(
            {
                "event": "accept",
                "qaddr_level": int(level),
                "qaddr_n": int(n),
                "qaddr_replacement": replacement,
                "qaddr_base_low42": int(bool(int(base) & ((1 << 42) - 1))),
                "qaddr_base_high": int(bool(int(base) >> 42)),
                "qaddr_entry_binding": binding,
                "qaddr_tag_path": "none",
            }
        )
        return True

    def sample_qaddr_tag(self, *, path: str) -> bool:
        """Sample CK-QADDR when Q is observed on cache/wake/refill tag output."""
        if path not in ("cache_req", "wake", "refill"):
            return False
        self.qaddr.sample(
            {
                "event": "tag",
                "qaddr_level": 0,
                "qaddr_n": 0,
                "qaddr_replacement": "not_applicable",
                "qaddr_base_low42": 0,
                "qaddr_base_high": 0,
                "qaddr_entry_binding": "none",
                "qaddr_tag_path": path,
            }
        )
        return True

    # -- FC-PMP / CK-PMP ---------------------------------------------------

    def sample_pmp_entry(self, *, entry_class: str) -> bool:
        """Sample CK-PMP entry classification (independent or shared modes)."""
        self.pmp.sample(
            {
                "event": "entry",
                "pmp_entry_class": entry_class,
                "pmp_decision": "none",
            }
        )
        return True

    def sample_pmp_decision(self, *, ld: bool, mmio: bool) -> bool:
        """Sample CK-PMP protection decision at the edge after entry handshake."""
        if ld and mmio:
            decision = "both"
        elif ld:
            decision = "ld_only"
        elif mmio:
            decision = "mmio_only"
        else:
            decision = "pass"
        self.pmp.sample(
            {
                "event": "decision",
                "pmp_entry_class": "none",
                "pmp_decision": decision,
            }
        )
        return True

    # -- FC-CACHEQ / CK-CACHEQ ---------------------------------------------

    _CACHEQ_DEFAULTS = {
        "cacheq_req_event": "none",
        "cacheq_req_slot": -1,
        "cacheq_resp_class": "none",
        "cacheq_hit_bit": -1,
        "cacheq_hit_priority": -1,
        "hit_sel_valid": 0,
        "cacheq_resp_ready": -1,
    }

    def sample_cacheq_request(
        self,
        *,
        req_valid: bool,
        req_ready: bool,
        slot: int,
        stalled_prev: bool = False,
        candidate_changed_lower: bool = False,
    ) -> bool:
        """Sample CK-CACHEQ on a rising edge where io_cache_req_valid=1."""
        if not req_valid:
            return False
        if req_ready:
            event = "handshake_after_stall" if stalled_prev else "handshake"
        else:
            event = "reselect_lower" if candidate_changed_lower else "stalled"
        record = dict(self._CACHEQ_DEFAULTS)
        record.update(
            {
                "event": "cache_req",
                "cacheq_req_event": event,
                "cacheq_req_slot": int(slot),
            }
        )
        self.cacheq.sample(record)
        return True

    def sample_cacheq_response(
        self,
        *,
        order_matched: bool,
        hit: bool,
        target_q_low3: int = -1,
        hit_with_same_group_return: bool = False,
    ) -> bool:
        """Sample CK-CACHEQ at io_cache_resp_valid && io_cache_resp_ready."""
        if not order_matched:
            resp_class = "mismatch_order"
        elif hit:
            resp_class = "match_hit"
        else:
            resp_class = "match_miss"
        hit_sel_valid = int(bool(order_matched and hit))
        record = dict(self._CACHEQ_DEFAULTS)
        record.update(
            {
                "event": "cache_resp",
                "cacheq_resp_class": resp_class,
                "cacheq_hit_bit": int(target_q_low3) & 7 if hit_sel_valid else -1,
                "cacheq_hit_priority": int(bool(hit_with_same_group_return))
                if hit_sel_valid
                else -1,
                "hit_sel_valid": hit_sel_valid,
            }
        )
        self.cacheq.sample(record)
        return True

    def sample_cacheq_ready(self, *, resp_ready: bool) -> bool:
        """Sample CK-CACHEQ ready level while an unanswered query exists and no flush."""
        record = dict(self._CACHEQ_DEFAULTS)
        record.update(
            {
                "event": "cache_ready_watch",
                "cacheq_resp_ready": int(bool(resp_ready)),
            }
        )
        self.cacheq.sample(record)
        return True

    # -- FC-MEMREAD / CK-MEMREAD -------------------------------------------

    def sample_memread(
        self,
        *,
        event: str,
        mask_bits: int,
        slot: int = -1,
        rr_history: int = -1,
        rr_step: str = "none",
        bound_slots: int = 0,
        base_live: str = "none",
    ) -> bool:
        """Sample CK-MEMREAD for one active mem-read cycle classification.

        ``event`` is one of handshake, stalled_ready0, mask_change_reselect,
        all_masked_wait, flush_gated_grant or inactive.  ``mask_bits`` is the
        8-bit io_mem_req_mask value on that edge.
        """
        if event == "inactive":
            return False
        active_bits = int(mask_bits) & 0xFF
        popcount = active_bits.bit_count()
        if popcount == 0:
            mask_class = "none"
        elif popcount == 1:
            mask_class = "single"
        elif popcount == 8:
            mask_class = "all"
        else:
            mask_class = "partial"
        self.memread.sample(
            {
                "event": event,
                "memread_event": event,
                "memread_mask_class": mask_class,
                "memread_slot": int(slot) if event == "handshake" else -1,
                "memread_rr_history": int(rr_history) if event == "handshake" else -1,
                "memread_rr_step": rr_step if event == "handshake" else "none",
                "memread_bound_slots": int(bound_slots) if event == "handshake" else 0,
                "memread_base_live": base_live if event == "handshake" else "none",
            }
        )
        return True

    # -- FC-MEMDATA / CK-MEMDATA -------------------------------------------

    def sample_memdata_return(
        self,
        *,
        id_match: str,
        extract_valid: bool = False,
        word_index: int = -1,
        byte_index: int = -1,
        bit_index: int = -1,
        bound_slots: int = 0,
    ) -> bool:
        """Sample CK-MEMDATA at io_mem_resp_valid using the independent wait model."""
        valid = bool(extract_valid and id_match == "exact_match")
        self.memdata.sample(
            {
                "event": "mem_resp",
                "memdata_id_match": id_match,
                "extract_valid": int(valid),
                "memdata_word": int(word_index) if valid else -1,
                "memdata_byte": int(byte_index) if valid else -1,
                "memdata_bit": int(bit_index) if valid else -1,
                "memdata_bound_slots": int(bound_slots) if valid else 0,
            }
        )
        return True

    # -- FC-BYPASS / CK-BYPASS ---------------------------------------------

    def sample_bypass_eval(self, *, binding_kind: str) -> bool:
        """Sample CK-BYPASS at a new entry or cache miss sharing evaluation edge."""
        self.bypass.sample(
            {
                "event": "share_eval",
                "bypass_binding": binding_kind,
            }
        )
        return True

    # -- FC-RESULT / CK-RESULT ---------------------------------------------

    def sample_result(
        self,
        *,
        present: bool,
        ready: bool,
        slot: int = -1,
        pending_ready_count: int = 0,
        replaced_lower: bool = False,
        withdrawn_by_wake: bool = False,
    ) -> bool:
        """Sample CK-RESULT for one result display/withdraw edge."""
        if withdrawn_by_wake:
            event = "withdraw_wake"
            present_now = False
        elif present and ready:
            event = "handshake"
            present_now = True
        elif present:
            event = "replace_lower" if replaced_lower else "stalled"
            present_now = True
        else:
            return False
        self.result.sample(
            {
                "event": "result_activity",
                "result_event": event,
                "result_present": int(present_now),
                "result_slot": int(slot) if present_now else -1,
                "result_pending": int(pending_ready_count) if present_now else 0,
            }
        )
        return True

    # -- FC-WAIT / CK-WAIT -------------------------------------------------

    def sample_wait(self, *, event: str, stall_length: int | None = None) -> bool:
        """Sample CK-WAIT for one classified wait/block/reselect event."""
        if event == "none":
            return False
        if stall_length is None:
            persistence = "none"
        elif int(stall_length) <= 1:
            persistence = "one_cycle"
        else:
            persistence = "multi_cycle"
        self.wait.sample(
            {
                "wait_event": event,
                "wait_persistence": persistence,
            }
        )
        return True

    # -- FC-WAKE / CK-WAKE -------------------------------------------------

    _WAKE_DEFAULTS = {
        "event": "wake_event",
        "wake_eligibility": "none",
        "wake_level": -1,
        "wake_bypassed": -1,
        "wake_n": -1,
        "wake_cf": -1,
        "wake_cf_valid": 0,
        "wake_event": "none",
    }

    def sample_wake_display(
        self,
        *,
        level: int,
        hptw_bypassed: int,
        n: int,
        cf: int,
        wake_valid: bool,
        wake_ready: bool,
    ) -> bool:
        """Sample CK-WAKE when a slot result is displayed (resp/wake presentation edge)."""
        failures = []
        if level != 0:
            failures.append("level")
        if hptw_bypassed != 0:
            failures.append("bypassed")
        if n != 0:
            failures.append("n")
        if not failures:
            eligibility = "eligible"
        elif len(failures) == 1:
            eligibility = {
                "level": "level_only",
                "bypassed": "bypass_only",
                "n": "n_only",
            }[failures[0]]
        else:
            eligibility = "multi"
        if wake_valid:
            if eligibility == "eligible":
                wake_event = "direct_ready" if wake_ready else "direct_stall"
            else:
                wake_event = "unexpected_wake"
        else:
            wake_event = "ineligible_no_wake" if eligibility != "eligible" else "unexpected_missing"
        cf_valid = bool(wake_valid and cf in (0, 1))
        record = dict(self._WAKE_DEFAULTS)
        record.update(
            {
                "event": "display",
                "wake_eligibility": eligibility,
                "wake_level": int(level),
                "wake_bypassed": int(hptw_bypassed),
                "wake_n": int(n),
                "wake_cf": int(cf) if cf_valid else -1,
                "wake_cf_valid": int(cf_valid),
                "wake_event": wake_event,
            }
        )
        self.wake.sample(record)
        return True

    def sample_wake_event(self, *, event: str) -> bool:
        """Sample CK-WAKE for held/resume/flush/reset wake events."""
        record = dict(self._WAKE_DEFAULTS)
        record.update(
            {
                "event": "wake_event",
                "wake_event": event,
            }
        )
        self.wake.sample(record)
        return True

    # -- FC-FILL / CK-FILL -------------------------------------------------

    def sample_fill(self, *, source: str, event: str) -> bool:
        """Sample CK-FILL for one displayed/repeated/suppressed fill observation."""
        self.fill.sample(
            {
                "fill_source": source,
                "fill_event": event,
            }
        )
        return True

    # -- FC-FLUSH / CK-FLUSH -----------------------------------------------

    def sample_flush(
        self,
        *,
        sources: Iterable[str] | str = (),
        event: str = "watch",
    ) -> bool:
        """Sample CK-FLUSH for flush source combinations and classified flush events."""
        if sources is None:
            active: set[str] = set()
        elif isinstance(sources, str):
            active = set() if sources in ("", "none") else {sources}
        else:
            active = {name for name in sources if name in _FLUSH_SOURCE_NAMES}
        if len(active) == 0:
            source_class = "none"
        elif len(active) == 1:
            source_class = next(iter(active))
        else:
            source_class = "multi"
        self.flush.sample(
            {
                "flush_source": source_class,
                "flush_event": event,
            }
        )
        return True

    # -- FC-RESET / CK-RESET -----------------------------------------------

    def sample_reset(self, *, event: str) -> bool:
        """Sample CK-RESET for one classified reset assertion/hold/release event."""
        if event == "none":
            return False
        self.reset.sample({"reset_event": event})
        return True

    # -- helpers ------------------------------------------------------------

    def report(self) -> dict[str, Any]:
        """Return per-group Toffee reports for local debug/assertions."""
        return {name: group.report() for name, group in self.groups.items()}


__all__ = [
    "BYPASS_DEF",
    "BitmapCoverageCollector",
    "CACHEQ_DEF",
    "ENQ_DEF",
    "FILL_DEF",
    "FLUSH_DEF",
    "FORMAL_DEFINITIONS",
    "MEMDATA_DEF",
    "MEMREAD_DEF",
    "PMP_DEF",
    "QADDR_DEF",
    "RESET_DEF",
    "RESULT_DEF",
    "SAMPLING_CONTRACT",
    "WAIT_DEF",
    "WAKE_DEF",
    "create_coverage_groups",
]
