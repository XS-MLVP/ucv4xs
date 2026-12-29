"""Functional coverage model for dut:slice (top Slice_4).

Basis: ``derive`` -- staged RTL (``inputs/rtl/``) plus
``ut_project/docs/spec/design/slice.md`` (7 FG / 25 FC / 25 CK) and
``ut_project/docs/spec/verification/slice.md`` (56 scenarios / 107
``behavior_matrix`` rows).  No independent CHI/OpenLLC/Slice contract was
provided, so every requirement stays ``inferred``/``open`` and this module never
claims a hit or a verified behavior by itself.

Design summary
--------------
* One formal ``CoverGroupDef`` per observed event family (channels, handshakes,
  directory/data outcomes, side-band and reset) plus one ``behavior_matrix``
  group that carries the FG x result-domain cross from verification spec
  section 1.2.
* Every formal point/cross carries ``goal=100`` (task policy: default goal 100
  per positive-weight group/point/cross).  No bin is hidden with ``weight=0``,
  ignore or lowered goal.  Gaps of the behavior matrix are kept in
  ``GAP_MATRIX_ROWS`` and are deliberately *not* turned into required hits.
* Every cover point description starts with the literal ``[CK-...]`` (or
  ``[CK-..., CK-...]`` when one observation legitimately feeds two checkpoints)
  to declare the checkpoint association.  Outcome domains and independently
  failing behaviors are split into separate bins, never merged.
* Counting source is recorded per point/group: ``DUT 实测`` is an observed
  handshake/pin/field snapshot captured by a monitor at the stated phase;
  ``比较事件`` is recorded by the checker at the ``ut_check`` comparison point
  (used only by the behavior-matrix cross).  Scenario names alone never sample
  a bin.

Sampling interface
------------------
This stage declares the sampling entry points; environment wiring and real
execution happen later.  ``SliceCoverage`` instantiates every formal group
(``capture=True`` by default) and exposes one explicit ``sample_*`` method per
event family.  Each method expects a snapshot taken at the documented phase:
the dict keys equal the cover-point names.  Callers must sample only on real
observed events (e.g. ``io_out_tx_req`` ``valid && ready`` on a rising clock
edge) and must not sample planned/expected values as if they were DUT output.
The documented snapshot schema for each family is the tuple of point names in
the matching ``*_POINTS`` constant below.

Device -> group mapping (FG / CK):

* FG-REQ-INGRESS: ``REQ_HS`` (CK-REQ-HS), ``REQ_ADDR_ACCEPT`` + ``DOWN_REQ``
  (CK-REQ-DECODE), ``REQ_ID_ALLOC`` + ``REQ_ID_PROJECTION`` (CK-REQ-ID),
  ``DOWN_REQ`` + ``UP_IDENTITY`` (CK-REQ-PASS), ``HAZARD`` (CK-REQ-HAZARD)
* FG-CACHE-LOOKUP: ``DIR_LOOKUP``, ``DIR_WAYS_SELF``, ``DIR_WAYS_CLIENT``,
  ``DIR_WRITE_CONFLICT`` (CK-DIR-READ), ``DIR_UPDATE`` + ``DIR_WRITEBACK_DATA``
  (CK-DIR-UPDATE), ``DATA_ARRAY_READ`` + ``DATA_ARRAY_BEATS`` +
  ``DATA_ARRAY_UNINIT`` (CK-DATA-ARRAY), ``OPCODE_CLASS`` (CK-OPCODE-CLASS).
  CK-OPCODE-UNKNOWN has no formal hit (basis open, legal input domain unknown).
* FG-REFILL: ``REFILL_SRC``, ``REFILL_BEAT_ORDER``, ``REFILL_SNOOP_ACK``,
  ``REFILL_OCC`` (CK-REFILL)
* FG-MEM-DOWN: ``DOWN_REQ`` (CK-MEM-REQ), ``MEM_DAT_BEATS``,
  ``MEM_DAT_HOLD``, ``MEM_DAT_ACCEPT`` (CK-MEM-DAT), ``MEM_RSP``
  (CK-MEM-RSP), ``MEM_BYPASS`` (CK-MEM-BYPASS)
* FG-RSP-UP: ``RSP_CHAN`` (CK-RSP-CHAN), ``DAT_CHAN_BEATS`` +
  ``DAT_CHAN_HOLD`` + ``DAT_CHAN_ACCEPT`` (CK-DAT-CHAN), ``SNP_CHAN``
  (CK-SNP-CHAN), ``SNP_RSP`` + ``SNP_RSP_DATA`` (CK-SNP-RSP), ``COMPLETE``
  (CK-COMPLETE)
* FG-SIDEBAND: ``L3MISS`` (CK-L3MISS), ``SNPMASK`` (CK-SNPMASK)
* FG-RESET: ``RESET`` (CK-CLK-RST), ``RST_SWEEP`` (CK-RST-SWEEP),
  ``RST_INFLIGHT`` (CK-RST-INFLIGHT)
* Cross: ``BEHAVIOR_MATRIX`` (FG x result-domain cells required by
  verification spec section 1.2)
"""

from __future__ import annotations

from typing import Any, Mapping

from toffee import Bin, CoverGroupDef, CoverPointDef, CrossDef

__all__ = [
    "SliceCoverage",
    "FORMAL_GROUP_DEFS",
    "GROUP_BY_NAME",
    "CK_COVERAGE_ASSOCIATIONS",
    "CK_SCENARIOS",
    "PLANNED_MATRIX_ROWS",
    "GAP_MATRIX_ROWS",
    "GAP_ONLY_CKS",
    "assert_model_consistency",
    "coverage_definition_summary",
]


# ===========================================================================
# FG-REQ-INGRESS
# ===========================================================================

REQ_HS = CoverGroupDef(
    "req_hs",
    (
        CoverPointDef(
            "req_hs_occ",
            {
                "empty_accepted": Bin.values("empty_accepted"),
                "partial_accepted": Bin.values("partial_accepted"),
                "full_blocked": Bin.values("full_blocked"),
                "full_resume_accepted": Bin.values("full_resume_accepted"),
            },
            goal=100.0,
            description=(
                "[CK-REQ-HS] 请求入口握手结果域：空缓冲受理/部分占用受理/"
                "8项满ready=0阻塞/排空恢复受理；计数来源=DUT实测io_in_tx_req"
                "握手与独立输入台账占用；采样相位=clock上升沿valid&&ready或满阻断拍"
            ),
        ),
        CoverPointDef(
            "req_hs_hold",
            {
                "no_hold": Bin.values(0),
                "hold_ge1": Bin.range(1, 1000),
            },
            goal=100.0,
            description=(
                "[CK-REQ-HS] io_in_tx_req在ready=0期间的保持拍数；"
                "计数来源=DUT实测每次受理前连续ready=0拍数；采样相位=受理上升沿"
            ),
        ),
    ),
    goal=100.0,
    description=(
        "FG-REQ-INGRESS / CK-REQ-HS：请求入口握手与背压保持；"
        "规划覆盖点cp_req_hs_occ/cp_req_hs_hold；合法输入前提为CHI合法请求"
    ),
)

REQ_ADDR_ACCEPT = CoverGroupDef(
    "req_addr_accept",
    (
        CoverPointDef(
            "addr_bank",
            {
                "bank_0": Bin.values(0),
                "bank_1": Bin.values(1),
                "bank_2": Bin.values(2),
                "bank_3": Bin.values(3),
            },
            goal=100.0,
            description=(
                "[CK-REQ-DECODE] 已受理请求地址addr[7:6]的bank取值域0..3；"
                "计数来源=DUT实测io_in_tx_req握手地址；采样相位=受理上升沿"
            ),
        ),
        CoverPointDef(
            "addr_set_band",
            {
                "set_low": Bin.range(0, 511),
                "set_high": Bin.range(4096, 8191),
            },
            goal=100.0,
            description=(
                "[CK-REQ-DECODE] 已受理请求地址addr[20:8]的set边界带（低/高）；"
                "计数来源=DUT实测io_in_tx_req握手地址；采样相位=受理上升沿"
            ),
        ),
    ),
    goal=100.0,
    description=(
        "FG-REQ-INGRESS / CK-REQ-DECODE：受理地址bank与set边界；"
        "规划覆盖点cp_addr_set_bank；合法48-bit CHI地址"
    ),
)

DOWN_REQ = CoverGroupDef(
    "down_req",
    (
        CoverPointDef(
            "down_addr_low6",
            {"zero": Bin.values(0)},
            goal=100.0,
            description=(
                "[CK-REQ-DECODE, CK-REQ-PASS, CK-MEM-REQ] "
                "io_out_tx_req握手地址低6位强制为0；计数来源=DUT实测下游地址；"
                "采样相位=io_out_tx_req上升沿valid&&ready"
            ),
        ),
        CoverPointDef(
            "down_size",
            {"size6": Bin.values(6)},
            goal=100.0,
            description=(
                "[CK-REQ-PASS] io_out_tx_req握手size改写为3'h6；"
                "计数来源=DUT实测下游payload；采样相位=io_out_tx_req握手沿"
            ),
        ),
        CoverPointDef(
            "down_order",
            {"order0": Bin.values(0)},
            goal=100.0,
            description=(
                "[CK-REQ-PASS] io_out_tx_req握手order改写为0；"
                "计数来源=DUT实测下游payload；采样相位=io_out_tx_req握手沿"
            ),
        ),
        CoverPointDef(
            "down_req_opcode",
            {
                "opcode_4": Bin.values(4),
                "opcode_1d": Bin.values(29),
            },
            goal=100.0,
            description=(
                "[CK-REQ-PASS, CK-MEM-REQ] io_out_tx_req下游请求opcode取7'h4或7'h1D；"
                "计数来源=DUT实测下游payload；采样相位=io_out_tx_req握手沿"
            ),
        ),
        CoverPointDef(
            "backpressure_len",
            {
                "none": Bin.values(0),
                "one": Bin.values(1),
                "ge2": Bin.range(2, 1000),
            },
            goal=100.0,
            description=(
                "[CK-REQ-PASS] 下游请求ready=0背压长度（0/1/>=2拍）；"
                "计数来源=DUT实测；采样相位=io_out_tx_req握手前连续ready=0拍数"
            ),
        ),
        CoverPointDef(
            "mem_req_inflight",
            {
                "inflight_1": Bin.values(1),
                "inflight_mid": Bin.range(2, 15),
                "inflight_16": Bin.values(16),
            },
            goal=100.0,
            description=(
                "[CK-MEM-REQ] 下游在途内存事务数（1/中间/16边界）；"
                "计数来源=DUT实测io_out_tx_req/dat与响应台账的未结清计数；"
                "采样相位=io_out_tx_req握手沿"
            ),
        ),
        CoverPointDef(
            "mem_req_hold",
            {
                "no_hold": Bin.values(0),
                "hold_ge1": Bin.range(1, 1000),
            },
            goal=100.0,
            description=(
                "[CK-MEM-REQ] io_out_tx_req在ready=0期间valid/payload保持拍数；"
                "计数来源=DUT实测；采样相位=io_out_tx_req握手沿"
            ),
        ),
    ),
    goal=100.0,
    description=(
        "FG-REQ-INGRESS + FG-MEM-DOWN：io_out_tx_req字段改写/对齐/背压/在途边界；"
        "规划覆盖点cp_down_req_fields/cp_backpressure_len/cp_mem_req_opcode/"
        "cp_mem_req_inflight/cp_mem_req_hold；合法激励需下游ready可解除且<=16在途"
    ),
)

REQ_ID_ALLOC = CoverGroupDef(
    "req_id_alloc",
    (
        CoverPointDef(
            "req_id_bank",
            {
                "bank_0": Bin.values(0),
                "bank_1": Bin.values(1),
                "bank_2": Bin.values(2),
                "bank_3": Bin.values(3),
            },
            goal=100.0,
            description=(
                "[CK-REQ-ID] reqID的bank[1:0]取值域（来自受理地址addr[7:6]）；"
                "计数来源=DUT实测受理地址；采样相位=io_in_tx_req握手上升沿"
            ),
        ),
        CoverPointDef(
            "req_id_pool",
            {
                "low": Bin.range(0, 170),
                "mid": Bin.range(171, 340),
                "high": Bin.range(341, 511),
            },
            goal=100.0,
            description=(
                "[CK-REQ-ID] 独立9-bit id_pool计数模型的低/中/高区间；"
                "计数来源=独立计数模型与DUT实测受理事件；采样相位=受理上升沿"
            ),
        ),
        CoverPointDef(
            "req_id_phase",
            {
                "pre_wrap": Bin.values("pre_wrap"),
                "wrap_511": Bin.values("wrap_511"),
                "wrap_0": Bin.values("wrap_0"),
                "post_wrap": Bin.values("post_wrap"),
            },
            goal=100.0,
            description=(
                "[CK-REQ-ID] 512次受理回绕相位（pre_wrap/wrap_511/wrap_0/post_wrap）；"
                "计数来源=独立id_pool计数模型逐笔登记；采样相位=受理上升沿"
            ),
        ),
    ),
    goal=100.0,
    description=(
        "FG-REQ-INGRESS / CK-REQ-ID：reqID分配域（bank/id_pool区间/回绕相位）；"
        "规划覆盖点cp_req_id_bank/cp_req_id_pool/cp_req_id_phase"
    ),
)

REQ_ID_PROJECTION = CoverGroupDef(
    "req_id_projection",
    (
        CoverPointDef(
            "req_id_projection",
            {
                "down_txnid": Bin.values("down_txnid"),
                "snoop_txnid": Bin.values("snoop_txnid"),
                "dat_dbid": Bin.values("dat_dbid"),
                "down_data_read_txnid_preserved": Bin.values(
                    "down_data_read_txnid_preserved"
                ),
            },
            goal=100.0,
            description=(
                "[CK-REQ-ID, CK-REQ-PASS] reqID在外部通道的投影路径"
                "（下游txnID/snoop txnID/上游dbID；数据读下游txnID保留原值）；"
                "计数来源=DUT实测io_out_tx_req/io_in_rx_snp/io_in_rx_dat字段与独立计数模型；"
                "采样相位=对应通道握手沿"
            ),
        ),
    ),
    goal=100.0,
    description=(
        "FG-REQ-INGRESS / CK-REQ-ID：reqID外部投影路径与身份配对；"
        "规划覆盖点cp_req_id_pool投影部分；完整12-bit reqID保持gap"
    ),
)

UP_IDENTITY = CoverGroupDef(
    "up_identity",
    (
        CoverPointDef(
            "up_identity_match",
            {"identity_match": Bin.values(1)},
            goal=100.0,
            description=(
                "[CK-REQ-PASS, CK-RSP-CHAN] 上游io_in_rx_rsp/dat的tgtID/srcID/txnID"
                "与独立输入台账逐笔一致（采样1=匹配）；计数来源=DUT实测与独立台账比较事件；"
                "采样相位=io_in_rx_rsp或io_in_rx_dat握手沿"
            ),
        ),
    ),
    goal=100.0,
    description=(
        "FG-REQ-INGRESS + FG-RSP-UP：上游身份配对；规划覆盖点"
        "M-REQ-PASS-UP-IDENTITY 与 M-RSP-CHAN-IDENT 的身份检查部分"
    ),
)

HAZARD = CoverGroupDef(
    "hazard",
    (
        CoverPointDef(
            "hazard_kind",
            {
                "same_set": Bin.values("same_set"),
                "same_addr": Bin.values("same_addr"),
                "mem_1d_same_tag_set": Bin.values("mem_1d_same_tag_set"),
            },
            goal=100.0,
            description=(
                "[CK-REQ-HAZARD] 冲突历史类型：同set[10:0]/同完整地址/在途7'h1D同"
                "{tag,set}；计数来源=DUT实测外部串行化与独立并发台账；"
                "采样相位=冲突序列外部结清窗口"
            ),
        ),
    ),
    goal=100.0,
    description=(
        "FG-REQ-INGRESS / CK-REQ-HAZARD：同set/同地址/在途memInfo冲突外部结果域；"
        "规划覆盖点cp_hazard"
    ),
)

# ===========================================================================
# FG-CACHE-LOOKUP
# ===========================================================================

DIR_LOOKUP = CoverGroupDef(
    "dir_lookup",
    (
        CoverPointDef(
            "dir_lookup",
            {
                "cold_miss": Bin.values("cold_miss"),
                "refilled_hit": Bin.values("refilled_hit"),
            },
            goal=100.0,
            description=(
                "[CK-DIR-READ] 目录查找结果：冷miss触发下游读/回填后命中不再下游读；"
                "计数来源=DUT实测下游读次数与响应/数据；采样相位=查找外部结清拍"
            ),
        ),
    ),
    goal=100.0,
    description=(
        "FG-CACHE-LOOKUP / CK-DIR-READ：命中/未命中外部结果域；"
        "规划覆盖点cp_dir_lookup"
    ),
)

DIR_WAYS_SELF = CoverGroupDef(
    "dir_ways_self",
    (
        CoverPointDef(
            "self_capacity",
            {
                "first_fill": Bin.values("first_fill"),
                "fill_16": Bin.values("fill_16"),
                "replace_17th": Bin.values("replace_17th"),
            },
            goal=100.0,
            description=(
                "[CK-DIR-READ] self目录可观察容量结果域：首次填充/16个不同tag共存/"
                "第17个触发替换；计数来源=DUT实测下游读写回与上游结果及独立缓存模型；"
                "采样相位=同set填充序列外部结清拍（不推断内部物理way）"
            ),
        ),
    ),
    goal=100.0,
    description=(
        "FG-CACHE-LOOKUP / CK-DIR-READ：self 16路容量填充与替换边界；"
        "规划覆盖点cp_self_capacity；内部way编号保持gap"
    ),
)

DIR_WAYS_CLIENT = CoverGroupDef(
    "dir_ways_client",
    (
        CoverPointDef(
            "client_capacity",
            {
                "fill_10": Bin.values("fill_10"),
                "replace_11th": Bin.values("replace_11th"),
            },
            goal=100.0,
            description=(
                "[CK-DIR-READ] client目录可观察容量结果域：10个不同tag条目共存/"
                "第11个触发替换；计数来源=DUT实测peer命中/snoop外部后果与独立缓存模型；"
                "采样相位=同clients_set序列外部结清拍（不推断内部物理way）"
            ),
        ),
    ),
    goal=100.0,
    description=(
        "FG-CACHE-LOOKUP / CK-DIR-READ：client 10路容量填充与替换边界；"
        "规划覆盖点cp_client_capacity；内部way/meta保持gap"
    ),
)

DIR_WRITE_CONFLICT = CoverGroupDef(
    "dir_write_conflict",
    (
        CoverPointDef(
            "dir_read_conflict",
            {"write_same_cycle": Bin.values("write_same_cycle")},
            goal=100.0,
            description=(
                "[CK-DIR-READ] 目录写回同拍尝试读被阻塞；计数来源=DUT实测后续"
                "命中/写回外部后果；采样相位=写回同拍读冲突序列结清拍"
            ),
        ),
    ),
    goal=100.0,
    description=(
        "FG-CACHE-LOOKUP / CK-DIR-READ：同拍目录写/读冲突；"
        "规划覆盖点cp_dir_read_conflict"
    ),
)

DIR_UPDATE = CoverGroupDef(
    "dir_update",
    (
        CoverPointDef(
            "dir_update",
            {
                "clean_hit_8": Bin.values("clean_hit_8"),
                "clean_hit_9": Bin.values("clean_hit_9"),
                "invalid_10": Bin.values("invalid_10"),
                "dirty_clean": Bin.values("dirty_clean"),
                "dirty_invalidate": Bin.values("dirty_invalidate"),
                "readUnique": Bin.values("readUnique"),
                "makeUnique": Bin.values("makeUnique"),
                "readNotSharedDirty": Bin.values("readNotSharedDirty"),
                "stashOnceShared": Bin.values("stashOnceShared"),
            },
            goal=100.0,
            description=(
                "[CK-DIR-UPDATE] 目录更新外部结果域：clean命中7'h8/7'h9/7'hA、"
                "dirty写回clean/invalidate、readUnique/makeUnique/readNotSharedDirty、"
                "stashOnceShared；计数来源=DUT实测后续写回/snoop/命中后果与独立状态模型；"
                "采样相位=更新后同地址访问结清拍"
            ),
        ),
    ),
    goal=100.0,
    description=(
        "FG-CACHE-LOOKUP / CK-DIR-UPDATE：clean/dirty/exclusive/stash更新结果域；"
        "规划覆盖点cp_dir_update；meta位精确值保持gap"
    ),
)

DIR_WRITEBACK_DATA = CoverGroupDef(
    "dir_writeback_data",
    (
        CoverPointDef(
            "down_dat_bytes",
            {
                "beat0_consistent": Bin.values(0),
                "beat1_consistent": Bin.values(2),
            },
            goal=100.0,
            description=(
                "[CK-DIR-UPDATE] dirty写回io_out_tx_dat两拍数据与独立写入历史逐字节一致"
                "（采样值=dataID 0/2）；计数来源=DUT实测与独立512-bit数据历史比较事件；"
                "采样相位=io_out_tx_dat握手沿"
            ),
        ),
    ),
    goal=100.0,
    description=(
        "FG-CACHE-LOOKUP / CK-DIR-UPDATE：dirty写回512-bit数据一致性；"
        "规划覆盖点cp_down_dat_bytes"
    ),
)

DATA_ARRAY_READ = CoverGroupDef(
    "data_array_read",
    (
        CoverPointDef(
            "data_read_delay",
            {
                "bypass": Bin.values("bypass"),
                "one_cycle": Bin.values("one_cycle"),
                "ge2_cycles": Bin.values("ge2_cycles"),
            },
            goal=100.0,
            description=(
                "[CK-DATA-ARRAY] 写后读回延迟域：写缓冲旁路/1拍/>=2拍；"
                "计数来源=DUT实测写入历史与读回时刻；采样相位=io_in_rx_dat读回完成拍"
            ),
        ),
    ),
    goal=100.0,
    description=(
        "FG-CACHE-LOOKUP / CK-DATA-ARRAY：写后读回延迟/旁路窗口；"
        "规划覆盖点cp_data_read_delay"
    ),
)

DATA_ARRAY_BEATS = CoverGroupDef(
    "data_array_beats",
    (
        CoverPointDef(
            "data_readback_beat",
            {
                "beat0_match": Bin.values(0),
                "beat1_match": Bin.values(2),
            },
            goal=100.0,
            description=(
                "[CK-DATA-ARRAY] 写后读回数据拍与独立写入历史逐字节一致且dataID顺序"
                "为00后10（采样值=dataID 0/2）；计数来源=DUT实测与独立数据历史比较事件；"
                "采样相位=io_in_rx_dat每拍握手沿"
            ),
        ),
    ),
    goal=100.0,
    description=(
        "FG-CACHE-LOOKUP / CK-DATA-ARRAY：读回两拍顺序与内容；"
        "规划覆盖点M-DATA-ARRAY-READBACK"
    ),
)

DATA_ARRAY_UNINIT = CoverGroupDef(
    "data_array_uninit",
    (
        CoverPointDef(
            "data_uninit",
            {"after_reset": Bin.values("after_reset")},
            goal=100.0,
            description=(
                "[CK-DATA-ARRAY] 复位后未写地址读出不比对内容常量，仅核对两拍协议/"
                "保持/有界完成；计数来源=DUT实测io_in_rx_dat协议与完成窗口；"
                "采样相位=未写地址读结清拍"
            ),
        ),
    ),
    goal=100.0,
    description=(
        "FG-CACHE-LOOKUP / CK-DATA-ARRAY：复位后未初始化数据阵列读取；"
        "规划覆盖点cp_data_uninit；阵列内部内容保持gap"
    ),
)

OPCODE_CLASS = CoverGroupDef(
    "opcode_class",
    (
        CoverPointDef(
            "opcode",
            {
                "7": Bin.values(0x7),
                "26": Bin.values(0x26),
                "C": Bin.values(0xC),
                "8": Bin.values(0x8),
                "9": Bin.values(0x9),
                "A": Bin.values(0xA),
                "17": Bin.values(0x17),
                "1B": Bin.values(0x1B),
                "42": Bin.values(0x42),
                "22": Bin.values(0x22),
                "D": Bin.values(0xD),
            },
            goal=100.0,
            description=(
                "[CK-OPCODE-CLASS] 11个已分类chiOpcode各自至少一次合法请求"
                "（7/26/C/8/9/A/17/1B/42/22/D）；计数来源=DUT实测受理opcode；"
                "采样相位=请求受理并与外部后果结清的序列"
            ),
        ),
        CoverPointDef(
            "opcode_family",
            {
                "read": Bin.values("read"),
                "clean": Bin.values("clean"),
                "write": Bin.values("write"),
                "stash_release": Bin.values("stash_release"),
            },
            goal=100.0,
            description=(
                "[CK-OPCODE-CLASS] opcode动作族（读/clean/写/stash+release）；"
                "计数来源=DUT实测受理opcode按独立动作表分组；采样相位=请求受理拍"
            ),
        ),
    ),
    goal=100.0,
    description=(
        "FG-CACHE-LOOKUP / CK-OPCODE-CLASS：11个已分类opcode及动作族；"
        "规划覆盖点cp_opcode；分类语义本身保持gap；未分类opcode不得作为合法激励"
    ),
)

# ===========================================================================
# FG-REFILL
# ===========================================================================

REFILL_SRC = CoverGroupDef(
    "refill_src",
    (
        CoverPointDef(
            "refill_src",
            {
                "downstream": Bin.values("downstream"),
                "upstream_dat": Bin.values("upstream_dat"),
                "bypass": Bin.values("bypass"),
            },
            goal=100.0,
            description=(
                "[CK-REFILL] 回填数据来源：下游读数据/上游snoop数据/MemUnit bypass；"
                "计数来源=DUT实测io_in_rx_dat交付与独立数据历史；采样相位=回填交付完成拍"
            ),
        ),
    ),
    goal=100.0,
    description=(
        "FG-REFILL / CK-REFILL：回填来源结果域；规划覆盖点cp_refill_src；"
        "来源优先级与取消行为保持gap"
    ),
)

REFILL_BEAT_ORDER = CoverGroupDef(
    "refill_beat_order",
    (
        CoverPointDef(
            "refill_beat_order",
            {
                "order_0_then_2": Bin.values("order_0_then_2"),
                "order_2_then_0": Bin.values("order_2_then_0"),
            },
            goal=100.0,
            description=(
                "[CK-REFILL] 下游两拍io_out_rx_dat按dataID[1]到达顺序（0后2/2后0）"
                "均能组装；计数来源=DUT实测下游输入拍序与上游交付；采样相位=回填交付完成拍"
            ),
        ),
    ),
    goal=100.0,
    description=(
        "FG-REFILL / CK-REFILL：两拍回填数据到达顺序；规划覆盖点cp_refill_beat_order"
    ),
)

REFILL_SNOOP_ACK = CoverGroupDef(
    "refill_snoop_ack",
    (
        CoverPointDef(
            "snoop_ack_before_delivery",
            {"ack_gated": Bin.values(1)},
            goal=100.0,
            description=(
                "[CK-REFILL] 需snoop回执的回填在匹配io_in_tx_rsp(7'h1)后才完成、"
                "不提前交付（采样1=满足门控）；计数来源=DUT实测上游输入与交付时刻；"
                "采样相位=回执后交付完成拍"
            ),
        ),
    ),
    goal=100.0,
    description=(
        "FG-REFILL / CK-REFILL：snoop回执门控；规划覆盖点cp_snoop_ack_before_delivery"
    ),
)

REFILL_OCC = CoverGroupDef(
    "refill_occ",
    (
        CoverPointDef(
            "refill_occ",
            {
                "occ_0": Bin.values(0),
                "occ_mid": Bin.range(1, 15),
                "occ_near_16": Bin.values(16),
            },
            goal=100.0,
            description=(
                "[CK-REFILL] 回填在途占用（0/中间/接近16边界）；计数来源=DUT实测"
                "回填分配与结清台账；采样相位=回填分配/结清拍"
            ),
        ),
    ),
    goal=100.0,
    description=(
        "FG-REFILL / CK-REFILL：回填容量边界；规划覆盖点cp_refill_occ；"
        "16项满拒绝(canAlloc=0)保持gap"
    ),
)

# ===========================================================================
# FG-MEM-DOWN
# ===========================================================================

MEM_DAT_BEATS = CoverGroupDef(
    "mem_dat_beats",
    (
        CoverPointDef(
            "out_dat_beats",
            {
                "data0": Bin.values(0),
                "data1": Bin.values(2),
            },
            goal=100.0,
            description=(
                "[CK-MEM-DAT] io_out_tx_dat两拍dataID顺序00后10（采样值=dataID 0/2）；"
                "计数来源=DUT实测io_out_tx_dat握手沿payload；采样相位=每拍握手沿"
            ),
        ),
        CoverPointDef(
            "out_dat_check",
            {
                "data0_ok": Bin.values(0),
                "data1_ok": Bin.values(2),
            },
            goal=100.0,
            description=(
                "[CK-MEM-DAT] 每拍32字节dataCheck为对应数据逐字节~^的一致结果"
                "（采样值=dataID 0/2且仅在该拍一致时计入）；计数来源=DUT实测与"
                "独立数据历史比较事件；采样相位=io_out_tx_dat每拍握手沿"
            ),
        ),
    ),
    goal=100.0,
    description=(
        "FG-MEM-DOWN / CK-MEM-DAT：下游写数据两拍格式与dataCheck；"
        "规划覆盖点cp_out_dat_beats；字段语义保持gap"
    ),
)

MEM_DAT_HOLD = CoverGroupDef(
    "mem_dat_hold",
    (
        CoverPointDef(
            "out_dat_hold",
            {
                "beat0": Bin.values("beat0"),
                "beat1": Bin.values("beat1"),
                "between": Bin.values("between"),
            },
            goal=100.0,
            description=(
                "[CK-MEM-DAT] io_out_tx_dat ready=0背压保持位置（首拍/次拍/拍间）；"
                "计数来源=DUT实测；采样相位=背压保持恢复后的握手沿"
            ),
        ),
    ),
    goal=100.0,
    description=(
        "FG-MEM-DOWN / CK-MEM-DAT：下游写数据背压保持；规划覆盖点cp_out_dat_hold"
    ),
)

MEM_DAT_ACCEPT = CoverGroupDef(
    "mem_dat_accept",
    (
        CoverPointDef(
            "out_dat_accept",
            {
                "empty": Bin.values("empty"),
                "at_last_beat": Bin.values("at_last_beat"),
            },
            goal=100.0,
            description=(
                "[CK-MEM-DAT] 新写任务在缓冲空/末拍握手同拍被接受（两笔line无串扰）；"
                "计数来源=DUT实测io_out_tx_dat握手与独立写入历史；采样相位=任务接受拍"
            ),
        ),
    ),
    goal=100.0,
    description=(
        "FG-MEM-DOWN / CK-MEM-DAT：连续任务接受时机；规划覆盖点cp_out_dat_accept"
    ),
)

MEM_RSP = CoverGroupDef(
    "mem_rsp",
    (
        CoverPointDef(
            "mem_rsp",
            {
                "dat_two_beat": Bin.values("dat_two_beat"),
                "delayed": Bin.values("delayed"),
                "rsp_match": Bin.values("rsp_match"),
            },
            goal=100.0,
            description=(
                "[CK-MEM-RSP] 下游io_out_rx_dat两拍读数据组装/delayed延迟到达/"
                "io_out_rx_rsp按txnID匹配结清；计数来源=DUT实测下游输入与上游交付；"
                "采样相位=下游响应/数据配对结清拍"
            ),
        ),
        CoverPointDef(
            "mem_rsp_interleave",
            {
                "interleave_2": Bin.values(2),
                "interleave_ge3": Bin.range(3, 16),
            },
            goal=100.0,
            description=(
                "[CK-MEM-RSP] 多笔交错在途内存事务数（2/>=3）；"
                "计数来源=DUT实测未结清台账；采样相位=下游响应配对拍"
            ),
        ),
        CoverPointDef(
            "mem_rsp_delay",
            {
                "delay_1": Bin.values(1),
                "delay_ge2": Bin.range(2, 10000),
            },
            goal=100.0,
            description=(
                "[CK-MEM-RSP] 下游响应在请求握手后的因果延迟拍数（1/>=2）；"
                "计数来源=DUT实测请求与响应握手间隔；采样相位=下游响应/数据到达拍；"
                "不构造相对请求握手早于0拍的响应"
            ),
        ),
    ),
    goal=100.0,
    description=(
        "FG-MEM-DOWN / CK-MEM-RSP：下游响应/数据按txnID配对、延迟与交错；"
        "规划覆盖点cp_mem_rsp/cp_mem_rsp_interleave/cp_mem_rsp_delay；"
        "未匹配合法域外保持gap/out-of-domain"
    ),
)

MEM_BYPASS = CoverGroupDef(
    "mem_bypass",
    (
        CoverPointDef(
            "mem_bypass",
            {
                "same_tag_set_write": Bin.values("same_tag_set_write"),
                "urgent_read": Bin.values("urgent_read"),
            },
            goal=100.0,
            description=(
                "[CK-MEM-BYPASS] 同{tag,set}7'h1D在途时同地址写/clean与urgentRead竞争；"
                "计数来源=DUT实测下游请求/写数据与上游响应次数；"
                "采样相位=并发序列外部结清拍"
            ),
        ),
    ),
    goal=100.0,
    description=(
        "FG-MEM-DOWN / CK-MEM-BYPASS：冲突屏蔽/urgentRead外部后果；"
        "规划覆盖点cp_mem_bypass；内部fakeRsp路径保持gap"
    ),
)

# ===========================================================================
# FG-RSP-UP
# ===========================================================================

RSP_CHAN = CoverGroupDef(
    "rsp_chan",
    (
        CoverPointDef(
            "rsp_chan",
            {"basic_identity_match": Bin.values(1)},
            goal=100.0,
            description=(
                "[CK-RSP-CHAN] io_in_rx_rsp握手tgtID/srcID/txnID与独立台账配对且每笔"
                "恰好一次响应（采样1=基础响应满足）；计数来源=DUT实测与独立台账；"
                "采样相位=io_in_rx_rsp握手沿"
            ),
        ),
        CoverPointDef(
            "rsp_chan_hold",
            {
                "no_hold": Bin.values(0),
                "hold_ge1": Bin.range(1, 1000),
            },
            goal=100.0,
            description=(
                "[CK-RSP-CHAN] io_in_rx_rsp_ready=0期间valid/payload保持拍数；"
                "计数来源=DUT实测；采样相位=io_in_rx_rsp握手沿"
            ),
        ),
        CoverPointDef(
            "rsp_chan_agg",
            {
                "agg_1": Bin.values(1),
                "agg_2": Bin.values(2),
                "agg_ge3": Bin.range(3, 16),
            },
            goal=100.0,
            description=(
                "[CK-RSP-CHAN] 同拍/连续待交付响应汇聚数（1/2/>=3）；"
                "计数来源=DUT实测响应台账；采样相位=io_in_rx_rsp握手沿"
            ),
        ),
    ),
    goal=100.0,
    description=(
        "FG-RSP-UP / CK-RSP-CHAN：上游响应身份/背压/汇聚；"
        "规划覆盖点cp_rsp_chan/cp_rsp_chan_hold/cp_rsp_chan_agg；"
        "响应码与字段语义保持gap"
    ),
)

DAT_CHAN_BEATS = CoverGroupDef(
    "dat_chan_beats",
    (
        CoverPointDef(
            "in_dat_beats",
            {
                "data0": Bin.values(0),
                "data1": Bin.values(2),
            },
            goal=100.0,
            description=(
                "[CK-DAT-CHAN] io_in_rx_dat两拍dataID顺序00后10（采样值=dataID 0/2）；"
                "计数来源=DUT实测io_in_rx_dat握手沿payload；采样相位=每拍握手沿"
            ),
        ),
        CoverPointDef(
            "in_dat_check",
            {
                "data0_ok": Bin.values(0),
                "data1_ok": Bin.values(2),
            },
            goal=100.0,
            description=(
                "[CK-DAT-CHAN] 每拍dataCheck逐字节~^一致且be=全1、opcode=chiOpcode[3:0]"
                "（采样值=dataID 0/2且仅该拍一致时计入）；计数来源=DUT实测与独立数据历史；"
                "采样相位=io_in_rx_dat每拍握手沿"
            ),
        ),
    ),
    goal=100.0,
    description=(
        "FG-RSP-UP / CK-DAT-CHAN：上游读数据两拍格式与dataCheck；"
        "规划覆盖点cp_in_dat_beats；字段语义保持gap"
    ),
)

DAT_CHAN_HOLD = CoverGroupDef(
    "dat_chan_hold",
    (
        CoverPointDef(
            "in_dat_hold",
            {
                "beat0": Bin.values("beat0"),
                "beat1": Bin.values("beat1"),
                "between": Bin.values("between"),
            },
            goal=100.0,
            description=(
                "[CK-DAT-CHAN] io_in_rx_dat_ready=0背压保持位置（首拍/次拍/拍间）；"
                "计数来源=DUT实测；采样相位=背压恢复后的握手沿"
            ),
        ),
    ),
    goal=100.0,
    description=(
        "FG-RSP-UP / CK-DAT-CHAN：上游读数据背压保持；规划覆盖点cp_in_dat_hold"
    ),
)

DAT_CHAN_ACCEPT = CoverGroupDef(
    "dat_chan_accept",
    (
        CoverPointDef(
            "in_dat_accept",
            {
                "empty": Bin.values("empty"),
                "at_last_beat": Bin.values("at_last_beat"),
            },
            goal=100.0,
            description=(
                "[CK-DAT-CHAN] 连续读任务在缓冲空/末拍握手同拍被接受；"
                "计数来源=DUT实测io_in_rx_dat握手与独立写入历史；采样相位=任务接受拍"
            ),
        ),
    ),
    goal=100.0,
    description=(
        "FG-RSP-UP / CK-DAT-CHAN：连续读接受时机；规划覆盖点cp_in_dat_accept"
    ),
)

SNP_CHAN = CoverGroupDef(
    "snp_chan",
    (
        CoverPointDef(
            "snoop_addr_low3",
            {"low3_zero": Bin.values(0)},
            goal=100.0,
            description=(
                "[CK-REQ-DECODE, CK-SNP-CHAN] io_in_rx_snp地址为"
                "{addr[47:6],3'b000}、低3位为0；计数来源=DUT实测io_in_rx_snp握手地址；"
                "采样相位=io_in_rx_snp握手沿"
            ),
        ),
        CoverPointDef(
            "snp_chan",
            {
                "peer_hit": Bin.values("peer_hit"),
                "replace": Bin.values("replace"),
            },
            goal=100.0,
            description=(
                "[CK-SNP-CHAN] snoop触发来源：peer命中/替换(snpTask)；"
                "计数来源=DUT实测io_in_rx_snp握手与独立snoop期望；"
                "采样相位=io_in_rx_snp握手沿"
            ),
        ),
        CoverPointDef(
            "snp_chan_hold",
            {
                "no_hold": Bin.values(0),
                "hold_ge1": Bin.range(1, 1000),
            },
            goal=100.0,
            description=(
                "[CK-SNP-CHAN] io_in_rx_snp_ready=0期间valid/payload保持拍数；"
                "计数来源=DUT实测；采样相位=io_in_rx_snp握手沿"
            ),
        ),
        CoverPointDef(
            "snp_chan_burst",
            {
                "burst_1": Bin.values(1),
                "burst_2": Bin.values(2),
                "burst_ge3": Bin.range(3, 16),
            },
            goal=100.0,
            description=(
                "[CK-SNP-CHAN] 背靠背snoopTask连续个数（1/2/>=3）；"
                "计数来源=DUT实测与独立snoop台账；采样相位=每个snoop握手/序列结清拍"
            ),
        ),
    ),
    goal=100.0,
    description=(
        "FG-RSP-UP / CK-SNP-CHAN：snoop地址/来源/背压/连续任务；"
        "规划覆盖点cp_snp_addr/cp_snp_chan/cp_snp_chan_hold/cp_snp_chan_burst；"
        "字段语义与强制对齐合法性保持gap"
    ),
)

SNP_RSP = CoverGroupDef(
    "snp_rsp",
    (
        CoverPointDef(
            "snp_rsp",
            {
                "ack_opcode_1": Bin.values(1),
                "compack_opcode_2": Bin.values(2),
            },
            goal=100.0,
            description=(
                "[CK-SNP-RSP] io_in_tx_rsp按txnID匹配的回执opcode（7'h1/7'h2）；"
                "计数来源=DUT实测io_in_tx_rsp与随后交付；采样相位=回执采样拍"
            ),
        ),
    ),
    goal=100.0,
    description=(
        "FG-RSP-UP / CK-SNP-RSP：snoop回执ack/compack；"
        "规划覆盖点cp_snp_rsp；回执语义保持gap；未匹配属域外"
    ),
)

SNP_RSP_DATA = CoverGroupDef(
    "snp_rsp_data",
    (
        CoverPointDef(
            "snp_rsp_data",
            {
                "beat0": Bin.values("beat0"),
                "beat1": Bin.values("beat1"),
                "out_of_order": Bin.values("out_of_order"),
            },
            goal=100.0,
            description=(
                "[CK-SNP-RSP] io_in_tx_dat(7'h1)两拍按dataID[1]累积及乱序到达；"
                "计数来源=DUT实测上游输入与交付数据；采样相位=io_in_tx_dat每拍采样拍"
            ),
        ),
    ),
    goal=100.0,
    description=(
        "FG-RSP-UP / CK-SNP-RSP：snoop回执数据两拍累积；规划覆盖点cp_snp_rsp_data"
    ),
)

COMPLETE = CoverGroupDef(
    "complete",
    (
        CoverPointDef(
            "complete_finite",
            {"finite_settle": Bin.values(1)},
            goal=100.0,
            description=(
                "[CK-COMPLETE] 每笔已接受请求在有限窗口内结清且无悬决下游请求/"
                "未回执snoop（采样1=窗口内结清）；计数来源=DUT实测独立义务台账；"
                "采样相位=有限观察窗口审计拍"
            ),
        ),
        CoverPointDef(
            "complete_no_orphan",
            {"no_orphan": Bin.values(1)},
            goal=100.0,
            description=(
                "[CK-COMPLETE] 有限窗口内无孤立响应/数据（采样1=无孤立）；"
                "计数来源=DUT实测独立义务台账；采样相位=有限观察窗口审计拍"
            ),
        ),
        CoverPointDef(
            "complete_no_dup",
            {"no_dup": Bin.values(1)},
            goal=100.0,
            description=(
                "[CK-COMPLETE] 同一请求身份无重复外部响应/数据（采样1=无重复）；"
                "计数来源=DUT实测独立义务台账；采样相位=有限观察窗口审计拍"
            ),
        ),
    ),
    goal=100.0,
    description=(
        "FG-RSP-UP / CK-COMPLETE：有限结清/无孤立/无重复；"
        "规划覆盖点cp_complete；opcode义务映射保持open/gap"
    ),
)

# ===========================================================================
# FG-SIDEBAND
# ===========================================================================

L3MISS = CoverGroupDef(
    "l3miss",
    (
        CoverPointDef(
            "l3miss",
            {
                "hit_only": Bin.values("hit_only"),
                "miss_only": Bin.values("miss_only"),
                "released": Bin.values("released"),
                "mixed": Bin.values("mixed"),
                "miss_released_hit_pending": Bin.values("miss_released_hit_pending"),
            },
            goal=100.0,
            description=(
                "[CK-L3MISS] io_l3Miss组合电平关系域：仅命中/仅miss/释放后回0/"
                "hit-miss混合/miss先释放而hit仍在途；计数来源=DUT实测io_l3Miss与"
                "独立l3Miss关系模型；采样相位=指定拍组合采样（消费者采样约定保持gap）"
            ),
        ),
    ),
    goal=100.0,
    description=(
        "FG-SIDEBAND / CK-L3MISS：io_l3Miss关系与混合/释放历史；"
        "规划覆盖点cp_l3miss；采样拍与『全部miss』语义保持gap"
    ),
)

SNPMASK = CoverGroupDef(
    "snpmask",
    (
        CoverPointDef(
            "snpmask",
            {
                "snoop": Bin.values("snoop"),
                "no_snoop": Bin.values("no_snoop"),
                "revoked": Bin.values("revoked"),
            },
            goal=100.0,
            description=(
                "[CK-SNPMASK] io_snpMask_0组合电平：有snoop/无snoop/snoop任务撤销后回落；"
                "计数来源=DUT实测io_snpMask_0与独立snpVec期望；"
                "采样相位=逐拍组合采样（采样拍与多peer语义保持gap）"
            ),
        ),
    ),
    goal=100.0,
    description=(
        "FG-SIDEBAND / CK-SNPMASK：io_snpMask_0公式与撤销回落；"
        "规划覆盖点cp_snpmask；采样拍/多peer扩展语义保持gap"
    ),
)

# ===========================================================================
# FG-RESET
# ===========================================================================

RESET = CoverGroupDef(
    "reset",
    (
        CoverPointDef(
            "reset",
            {
                "idle": Bin.values("idle"),
                "hold_ge2": Bin.values("hold_ge2"),
                "inflight": Bin.values("inflight"),
                "async_assert_between_edges": Bin.values("async_assert_between_edges"),
            },
            goal=100.0,
            description=(
                "[CK-CLK-RST] 复位结果域：空闲复位/保持>=2拍/在途复位/两沿间异步断言；"
                "计数来源=DUT实测reset与各输出valid；采样相位=复位断言及释放首拍"
            ),
        ),
    ),
    goal=100.0,
    description=(
        "FG-RESET / CK-CLK-RST：空闲/在途异步复位输出valid清零与释放；"
        "规划覆盖点cp_reset；内部清零与阵列内容保持gap"
    ),
)

RST_SWEEP = CoverGroupDef(
    "rst_sweep",
    (
        CoverPointDef(
            "rst_sweep",
            {
                "during": Bin.values("during"),
                "after_window": Bin.values("after_window"),
            },
            goal=100.0,
            description=(
                "[CK-RST-SWEEP] reset释放后sweep窗口(约8193拍)内无目录读活动/"
                "窗口后请求推进与结清；计数来源=DUT实测入口接受与首个下游/上游活动时刻；"
                "采样相位=sweep窗口内与窗口后"
            ),
        ),
    ),
    goal=100.0,
    description=(
        "FG-RESET / CK-RST-SWEEP：sweep窗口门控与入口缓存；"
        "规划覆盖点cp_rst_sweep；精确拍数与首请求保证保持gap"
    ),
)

RST_INFLIGHT = CoverGroupDef(
    "rst_inflight",
    (
        CoverPointDef(
            "rst_inflight",
            {
                "request": Bin.values("request"),
                "mem": Bin.values("mem"),
                "snoop": Bin.values("snoop"),
                "new_txn_after": Bin.values("new_txn_after"),
            },
            goal=100.0,
            description=(
                "[CK-RST-INFLIGHT] 在途请求/下游内存事务/snoop存在时复位，以及复位后"
                "新事务正常完成；计数来源=DUT实测复位前后外部通道与新事务；"
                "采样相位=复位断言/释放后新事务结清拍"
            ),
        ),
    ),
    goal=100.0,
    description=(
        "FG-RESET / CK-RST-INFLIGHT：在途复位可见行为与新事务；"
        "规划覆盖点cp_rst_inflight；在途取消/丢弃/保留终态保持open/gap"
    ),
)

# ===========================================================================
# Verification section 1.2 FG x result-domain cross
# ===========================================================================

_BEHAVIOR_INCLUDE = (
    ("fg_req_ingress", "r1_normal_identity"),
    ("fg_req_ingress", "r2_backpressure_settle"),
    ("fg_req_ingress", "r3_boundary_wrap_capacity_replace"),
    ("fg_req_ingress", "r4_history_concurrency"),
    ("fg_cache_lookup", "r1_normal_identity"),
    ("fg_cache_lookup", "r2_backpressure_settle"),
    ("fg_cache_lookup", "r3_boundary_wrap_capacity_replace"),
    ("fg_cache_lookup", "r4_history_concurrency"),
    ("fg_refill", "r1_normal_identity"),
    ("fg_refill", "r2_backpressure_settle"),
    ("fg_refill", "r3_boundary_wrap_capacity_replace"),
    ("fg_refill", "r4_history_concurrency"),
    ("fg_mem_down", "r1_normal_identity"),
    ("fg_mem_down", "r2_backpressure_settle"),
    ("fg_mem_down", "r3_boundary_wrap_capacity_replace"),
    ("fg_mem_down", "r4_history_concurrency"),
    ("fg_rsp_up", "r1_normal_identity"),
    ("fg_rsp_up", "r2_backpressure_settle"),
    ("fg_rsp_up", "r3_boundary_wrap_capacity_replace"),
    ("fg_rsp_up", "r4_history_concurrency"),
    ("fg_sideband", "r1_normal_identity"),
    ("fg_sideband", "r2_backpressure_settle"),
    ("fg_sideband", "r4_history_concurrency"),
    ("fg_reset", "r1_normal_identity"),
    ("fg_reset", "r2_backpressure_settle"),
    ("fg_reset", "r3_boundary_wrap_capacity_replace"),
    ("fg_reset", "r4_history_concurrency"),
)

_BEHAVIOR_CKS = (
    "CK-REQ-HS, CK-REQ-DECODE, CK-REQ-ID, CK-REQ-PASS, CK-REQ-HAZARD, "
    "CK-DIR-READ, CK-DIR-UPDATE, CK-DATA-ARRAY, CK-OPCODE-CLASS, CK-REFILL, "
    "CK-MEM-REQ, CK-MEM-DAT, CK-MEM-RSP, CK-MEM-BYPASS, CK-RSP-CHAN, "
    "CK-DAT-CHAN, CK-SNP-CHAN, CK-SNP-RSP, CK-COMPLETE, CK-L3MISS, "
    "CK-SNPMASK, CK-CLK-RST, CK-RST-SWEEP, CK-RST-INFLIGHT"
)

BEHAVIOR_MATRIX = CoverGroupDef(
    "behavior_matrix",
    (
        CoverPointDef(
            "fg_family",
            {
                "fg_req_ingress": Bin.values("fg_req_ingress"),
                "fg_cache_lookup": Bin.values("fg_cache_lookup"),
                "fg_refill": Bin.values("fg_refill"),
                "fg_mem_down": Bin.values("fg_mem_down"),
                "fg_rsp_up": Bin.values("fg_rsp_up"),
                "fg_sideband": Bin.values("fg_sideband"),
                "fg_reset": Bin.values("fg_reset"),
            },
            goal=100.0,
            description=(
                "行为族维度（验证规格§1.2 七个FG）；计数来源=ut_check比较事件；"
                "采样相位=对应planned矩阵单元在真实DUT上完成比较时登记"
            ),
        ),
        CoverPointDef(
            "result_domain",
            {
                "r1_normal_identity": Bin.values("r1_normal_identity"),
                "r2_backpressure_settle": Bin.values("r2_backpressure_settle"),
                "r3_boundary_wrap_capacity_replace": Bin.values(
                    "r3_boundary_wrap_capacity_replace"
                ),
                "r4_history_concurrency": Bin.values("r4_history_concurrency"),
            },
            goal=100.0,
            description=(
                "结果域维度（验证规格§1.2 R1正常完成/R2背压结清/R3边界替换/"
                "R4历史并发）；计数来源=ut_check比较事件；采样相位=对应planned"
                "矩阵单元完成真实比较时登记"
            ),
        ),
    ),
    (
        CrossDef(
            "fg_family_x_result_domain",
            ("fg_family", "result_domain"),
            include=_BEHAVIOR_INCLUDE,
            description=(
                "[" + _BEHAVIOR_CKS + "] 行为族×结果域比较事件交叉（验证规格§1.2 "
                "27个planned单元组合）；计数来源=ut_check比较事件；"
                "采样相位=每个planned矩阵单元完成比较时按其真实FG/结果域采样"
            ),
        ),
    ),
    goal=100.0,
    description=(
        "验证规格§1.2 行为族×结果域矩阵交叉；"
        "每个included单元至少对应一个planned矩阵比较；R5 gap/出域不纳入正式目标"
    ),
)


# ===========================================================================
# Registry
# ===========================================================================

#: ``(group_definition, instance_suffix)`` pairs.  The instance suffix encodes
#: the FG scope so the functional report stays grouped by requirement area.
FORMAL_GROUP_DEFS = (
    (REQ_HS, "fg_req_ingress.req_hs"),
    (REQ_ADDR_ACCEPT, "fg_req_ingress.req_addr_accept"),
    (DOWN_REQ, "fg_req_ingress.down_req"),
    (REQ_ID_ALLOC, "fg_req_ingress.req_id_alloc"),
    (REQ_ID_PROJECTION, "fg_req_ingress.req_id_projection"),
    (UP_IDENTITY, "fg_req_ingress.up_identity"),
    (HAZARD, "fg_req_ingress.hazard"),
    (DIR_LOOKUP, "fg_cache_lookup.dir_lookup"),
    (DIR_WAYS_SELF, "fg_cache_lookup.dir_ways_self"),
    (DIR_WAYS_CLIENT, "fg_cache_lookup.dir_ways_client"),
    (DIR_WRITE_CONFLICT, "fg_cache_lookup.dir_write_conflict"),
    (DIR_UPDATE, "fg_cache_lookup.dir_update"),
    (DIR_WRITEBACK_DATA, "fg_cache_lookup.dir_writeback_data"),
    (DATA_ARRAY_READ, "fg_cache_lookup.data_array_read"),
    (DATA_ARRAY_BEATS, "fg_cache_lookup.data_array_beats"),
    (DATA_ARRAY_UNINIT, "fg_cache_lookup.data_array_uninit"),
    (OPCODE_CLASS, "fg_cache_lookup.opcode_class"),
    (REFILL_SRC, "fg_refill.refill_src"),
    (REFILL_BEAT_ORDER, "fg_refill.refill_beat_order"),
    (REFILL_SNOOP_ACK, "fg_refill.refill_snoop_ack"),
    (REFILL_OCC, "fg_refill.refill_occ"),
    (MEM_DAT_BEATS, "fg_mem_down.mem_dat_beats"),
    (MEM_DAT_HOLD, "fg_mem_down.mem_dat_hold"),
    (MEM_DAT_ACCEPT, "fg_mem_down.mem_dat_accept"),
    (MEM_RSP, "fg_mem_down.mem_rsp"),
    (MEM_BYPASS, "fg_mem_down.mem_bypass"),
    (RSP_CHAN, "fg_rsp_up.rsp_chan"),
    (DAT_CHAN_BEATS, "fg_rsp_up.dat_chan_beats"),
    (DAT_CHAN_HOLD, "fg_rsp_up.dat_chan_hold"),
    (DAT_CHAN_ACCEPT, "fg_rsp_up.dat_chan_accept"),
    (SNP_CHAN, "fg_rsp_up.snp_chan"),
    (SNP_RSP, "fg_rsp_up.snp_rsp"),
    (SNP_RSP_DATA, "fg_rsp_up.snp_rsp_data"),
    (COMPLETE, "fg_rsp_up.complete"),
    (L3MISS, "fg_sideband.l3miss"),
    (SNPMASK, "fg_sideband.snpmask"),
    (RESET, "fg_reset.reset"),
    (RST_SWEEP, "fg_reset.rst_sweep"),
    (RST_INFLIGHT, "fg_reset.rst_inflight"),
    (BEHAVIOR_MATRIX, "behavior_matrix.fg_x_result"),
)

GROUP_BY_NAME = {definition.name: definition for definition, _ in FORMAL_GROUP_DEFS}


# ===========================================================================
# Snapshot schema constants (keys == cover-point names)
# ===========================================================================

REQ_HS_POINTS = ("req_hs_occ", "req_hs_hold")
REQ_ADDR_ACCEPT_POINTS = ("addr_bank", "addr_set_band")
DOWN_REQ_POINTS = (
    "down_addr_low6",
    "down_size",
    "down_order",
    "down_req_opcode",
    "backpressure_len",
    "mem_req_inflight",
    "mem_req_hold",
)
REQ_ID_ALLOC_POINTS = ("req_id_bank", "req_id_pool", "req_id_phase")
REQ_ID_PROJECTION_POINTS = ("req_id_projection",)
UP_IDENTITY_POINTS = ("up_identity_match",)
HAZARD_POINTS = ("hazard_kind",)
DIR_LOOKUP_POINTS = ("dir_lookup",)
DIR_WAYS_SELF_POINTS = ("self_capacity",)
DIR_WAYS_CLIENT_POINTS = ("client_capacity",)
DIR_WRITE_CONFLICT_POINTS = ("dir_read_conflict",)
DIR_UPDATE_POINTS = ("dir_update",)
DIR_WRITEBACK_DATA_POINTS = ("down_dat_bytes",)
DATA_ARRAY_READ_POINTS = ("data_read_delay",)
DATA_ARRAY_BEATS_POINTS = ("data_readback_beat",)
DATA_ARRAY_UNINIT_POINTS = ("data_uninit",)
OPCODE_CLASS_POINTS = ("opcode", "opcode_family")
REFILL_SRC_POINTS = ("refill_src",)
REFILL_BEAT_ORDER_POINTS = ("refill_beat_order",)
REFILL_SNOOP_ACK_POINTS = ("snoop_ack_before_delivery",)
REFILL_OCC_POINTS = ("refill_occ",)
MEM_DAT_BEATS_POINTS = ("out_dat_beats", "out_dat_check")
MEM_DAT_HOLD_POINTS = ("out_dat_hold",)
MEM_DAT_ACCEPT_POINTS = ("out_dat_accept",)
MEM_RSP_POINTS = ("mem_rsp", "mem_rsp_interleave", "mem_rsp_delay")
MEM_BYPASS_POINTS = ("mem_bypass",)
RSP_CHAN_POINTS = ("rsp_chan", "rsp_chan_hold", "rsp_chan_agg")
DAT_CHAN_BEATS_POINTS = ("in_dat_beats", "in_dat_check")
DAT_CHAN_HOLD_POINTS = ("in_dat_hold",)
DAT_CHAN_ACCEPT_POINTS = ("in_dat_accept",)
SNP_CHAN_POINTS = ("snoop_addr_low3", "snp_chan", "snp_chan_hold", "snp_chan_burst")
SNP_RSP_POINTS = ("snp_rsp",)
SNP_RSP_DATA_POINTS = ("snp_rsp_data",)
COMPLETE_POINTS = ("complete_finite", "complete_no_orphan", "complete_no_dup")
L3MISS_POINTS = ("l3miss",)
SNPMASK_POINTS = ("snpmask",)
RESET_POINTS = ("reset",)
RST_SWEEP_POINTS = ("rst_sweep",)
RST_INFLIGHT_POINTS = ("rst_inflight",)
BEHAVIOR_MATRIX_POINTS = ("fg_family", "result_domain")

#: Complete point-name schema for every formal group.  ``record()`` uses this
#: registry so partial observations can be sampled without letting a newly
#: added point make an unrelated path fail or inventing a valid hit for it.
GROUP_POINT_SCHEMAS: dict[str, tuple[str, ...]] = {
    "req_hs": REQ_HS_POINTS,
    "req_addr_accept": REQ_ADDR_ACCEPT_POINTS,
    "down_req": DOWN_REQ_POINTS,
    "req_id_alloc": REQ_ID_ALLOC_POINTS,
    "req_id_projection": REQ_ID_PROJECTION_POINTS,
    "up_identity": UP_IDENTITY_POINTS,
    "hazard": HAZARD_POINTS,
    "dir_lookup": DIR_LOOKUP_POINTS,
    "dir_ways_self": DIR_WAYS_SELF_POINTS,
    "dir_ways_client": DIR_WAYS_CLIENT_POINTS,
    "dir_write_conflict": DIR_WRITE_CONFLICT_POINTS,
    "dir_update": DIR_UPDATE_POINTS,
    "dir_writeback_data": DIR_WRITEBACK_DATA_POINTS,
    "data_array_read": DATA_ARRAY_READ_POINTS,
    "data_array_beats": DATA_ARRAY_BEATS_POINTS,
    "data_array_uninit": DATA_ARRAY_UNINIT_POINTS,
    "opcode_class": OPCODE_CLASS_POINTS,
    "refill_src": REFILL_SRC_POINTS,
    "refill_beat_order": REFILL_BEAT_ORDER_POINTS,
    "refill_snoop_ack": REFILL_SNOOP_ACK_POINTS,
    "refill_occ": REFILL_OCC_POINTS,
    "mem_dat_beats": MEM_DAT_BEATS_POINTS,
    "mem_dat_hold": MEM_DAT_HOLD_POINTS,
    "mem_dat_accept": MEM_DAT_ACCEPT_POINTS,
    "mem_rsp": MEM_RSP_POINTS,
    "mem_bypass": MEM_BYPASS_POINTS,
    "rsp_chan": RSP_CHAN_POINTS,
    "dat_chan_beats": DAT_CHAN_BEATS_POINTS,
    "dat_chan_hold": DAT_CHAN_HOLD_POINTS,
    "dat_chan_accept": DAT_CHAN_ACCEPT_POINTS,
    "snp_chan": SNP_CHAN_POINTS,
    "snp_rsp": SNP_RSP_POINTS,
    "snp_rsp_data": SNP_RSP_DATA_POINTS,
    "complete": COMPLETE_POINTS,
    "l3miss": L3MISS_POINTS,
    "snpmask": SNPMASK_POINTS,
    "reset": RESET_POINTS,
    "rst_sweep": RST_SWEEP_POINTS,
    "rst_inflight": RST_INFLIGHT_POINTS,
    "behavior_matrix": BEHAVIOR_MATRIX_POINTS,
}

# -1 is outside every declared formal bin (all numeric bins are non-negative
# and every other bin uses a string value).  It marks a point as unobserved
# for one sampling call and therefore cannot fabricate a hit.
_UNOBSERVED_POINT = -1


# ===========================================================================
# Traceability metadata (CK -> points, CK -> scenarios, matrix disposition)
# ===========================================================================

#: Checkpoint -> formal cover point / cross names that declare ``[CK-...]``.
CK_COVERAGE_ASSOCIATIONS: dict[str, tuple[str, ...]] = {
    "CK-REQ-HS": ("req_hs_occ", "req_hs_hold"),
    "CK-REQ-DECODE": (
        "addr_bank",
        "addr_set_band",
        "down_addr_low6",
        "snoop_addr_low3",
    ),
    "CK-REQ-ID": (
        "req_id_bank",
        "req_id_pool",
        "req_id_phase",
        "req_id_projection",
    ),
    "CK-REQ-PASS": (
        "down_addr_low6",
        "down_size",
        "down_order",
        "down_req_opcode",
        "backpressure_len",
        "up_identity_match",
        "req_id_projection",
    ),
    "CK-REQ-HAZARD": ("hazard_kind",),
    "CK-DIR-READ": (
        "dir_lookup",
        "self_capacity",
        "client_capacity",
        "dir_read_conflict",
    ),
    "CK-DIR-UPDATE": ("dir_update", "down_dat_bytes"),
    "CK-DATA-ARRAY": (
        "data_read_delay",
        "data_readback_beat",
        "data_uninit",
    ),
    "CK-OPCODE-CLASS": ("opcode", "opcode_family"),
    "CK-REFILL": (
        "refill_src",
        "refill_beat_order",
        "snoop_ack_before_delivery",
        "refill_occ",
    ),
    "CK-MEM-REQ": (
        "down_addr_low6",
        "down_req_opcode",
        "mem_req_inflight",
        "mem_req_hold",
    ),
    "CK-MEM-DAT": (
        "out_dat_beats",
        "out_dat_check",
        "out_dat_hold",
        "out_dat_accept",
    ),
    "CK-MEM-RSP": ("mem_rsp", "mem_rsp_interleave", "mem_rsp_delay"),
    "CK-MEM-BYPASS": ("mem_bypass",),
    "CK-RSP-CHAN": (
        "up_identity_match",
        "rsp_chan",
        "rsp_chan_hold",
        "rsp_chan_agg",
    ),
    "CK-DAT-CHAN": (
        "in_dat_beats",
        "in_dat_check",
        "in_dat_hold",
        "in_dat_accept",
    ),
    "CK-SNP-CHAN": (
        "snoop_addr_low3",
        "snp_chan",
        "snp_chan_hold",
        "snp_chan_burst",
    ),
    "CK-SNP-RSP": ("snp_rsp", "snp_rsp_data"),
    "CK-COMPLETE": ("complete_finite", "complete_no_orphan", "complete_no_dup"),
    "CK-L3MISS": ("l3miss",),
    "CK-SNPMASK": ("snpmask",),
    "CK-CLK-RST": ("reset",),
    "CK-RST-SWEEP": ("rst_sweep",),
    "CK-RST-INFLIGHT": ("rst_inflight",),
}

#: Checkpoints that have only gap/out-of-domain matrix rows (no formal hit).
GAP_ONLY_CKS: tuple[str, ...] = ("CK-OPCODE-UNKNOWN",)

#: Checkpoint -> verification scenarios declared in section 5 (56 total).
CK_SCENARIOS: dict[str, tuple[str, ...]] = {
    "CK-REQ-HS": ("S-REQ-HS-ONE", "S-REQ-HS-FULL"),
    "CK-REQ-DECODE": ("S-REQ-DECODE-SPLIT",),
    "CK-REQ-ID": ("S-REQ-ID-BANK", "S-REQ-ID-WRAP"),
    "CK-REQ-PASS": ("S-REQ-PASS-FIELDS",),
    "CK-REQ-HAZARD": ("S-REQ-HAZARD-SET", "S-REQ-HAZARD-MEM"),
    "CK-DIR-READ": (
        "S-DIR-READ-HIT-MISS",
        "S-DIR-READ-WAYS",
        "S-DIR-READ-CLIENT-WAYS",
        "S-DIR-READ-WRITE-CONFLICT",
    ),
    "CK-DIR-UPDATE": (
        "S-DIR-UPDATE-CLEAN",
        "S-DIR-UPDATE-DIRTY",
        "S-DIR-UPDATE-EXCL",
        "S-DIR-UPDATE-STASH",
    ),
    "CK-DATA-ARRAY": ("S-DATA-ARRAY-WRITE-READ", "S-DATA-ARRAY-RESET-UNINIT"),
    "CK-OPCODE-CLASS": (
        "S-OPCODE-CLASS-READ",
        "S-OPCODE-CLASS-CLEAN",
        "S-OPCODE-CLASS-WRITE",
        "S-OPCODE-CLASS-STASH-REL",
    ),
    "CK-OPCODE-UNKNOWN": ("S-OPCODE-UNKNOWN-PENDING",),
    "CK-REFILL": (
        "S-REFILL-DOWNSTREAM",
        "S-REFILL-STASH",
        "S-REFILL-CAPACITY",
    ),
    "CK-MEM-REQ": ("S-MEM-REQ-BASIC", "S-MEM-REQ-BACKPRESSURE"),
    "CK-MEM-DAT": (
        "S-MEM-DAT-TWO-BEATS",
        "S-MEM-DAT-BACKPRESSURE",
        "S-MEM-DAT-CONSECUTIVE",
    ),
    "CK-MEM-RSP": ("S-MEM-RSP-READ", "S-MEM-RSP-ACK", "S-MEM-RSP-MULTI"),
    "CK-MEM-BYPASS": ("S-MEM-BYPASS-WRITE", "S-MEM-BYPASS-READ"),
    "CK-RSP-CHAN": (
        "S-RSP-CHAN-BASIC",
        "S-RSP-CHAN-BACKPRESSURE",
        "S-RSP-CHAN-AGG",
    ),
    "CK-DAT-CHAN": (
        "S-DAT-CHAN-BASIC",
        "S-DAT-CHAN-BACKPRESSURE",
        "S-DAT-CHAN-CONSEC",
    ),
    "CK-SNP-CHAN": (
        "S-SNP-CHAN-BASIC",
        "S-SNP-CHAN-BACKPRESSURE",
        "S-SNP-CHAN-MULTI",
    ),
    "CK-SNP-RSP": ("S-SNP-RSP-ACK", "S-SNP-RSP-COMPACK", "S-SNP-RSP-DATA"),
    "CK-COMPLETE": ("S-COMPLETE-FINITE",),
    "CK-L3MISS": ("S-L3MISS-HITMISS", "S-L3MISS-MIXED"),
    "CK-SNPMASK": ("S-SNPMASK-LEVEL",),
    "CK-CLK-RST": ("S-CLK-RST-IDLE", "S-CLK-RST-INFLIGHT"),
    "CK-RST-SWEEP": ("S-RST-SWEEP-WINDOW",),
    "CK-RST-INFLIGHT": ("S-RST-INFLIGHT-RECOVER",),
}

#: Checkpoint -> planned matrix row ids (75 total).
PLANNED_MATRIX_ROWS: dict[str, tuple[str, ...]] = {
    "CK-REQ-HS": (
        "M-REQ-HS-ONE",
        "M-REQ-HS-FULL-READY",
        "M-REQ-HS-FULL-RESUME",
        "M-REQ-HS-NOT-READY",
    ),
    "CK-REQ-DECODE": ("M-REQ-DECODE-DOWN-ADDR", "M-REQ-DECODE-SNP-ADDR"),
    "CK-REQ-ID": ("M-REQ-ID-PROJECTION", "M-REQ-ID-WRAP"),
    "CK-REQ-PASS": (
        "M-REQ-PASS-DOWN-FIELDS",
        "M-REQ-PASS-HOLD",
        "M-REQ-PASS-UP-IDENTITY",
        "M-REQ-PASS-DOWN-OPCODE",
    ),
    "CK-REQ-HAZARD": (
        "M-REQ-HAZARD-ORDER",
        "M-REQ-HAZARD-SETTLE",
        "M-REQ-HAZARD-MEM",
    ),
    "CK-DIR-READ": (
        "M-DIR-READ-MISS",
        "M-DIR-READ-HIT",
        "M-DIR-READ-WAY16",
        "M-DIR-READ-CLIENT10",
        "M-DIR-READ-WRBLOCK",
    ),
    "CK-DIR-UPDATE": (
        "M-DIR-UPDATE-CLEAN",
        "M-DIR-UPDATE-DIRTY",
        "M-DIR-UPDATE-EXCL",
        "M-DIR-UPDATE-STASH",
    ),
    "CK-DATA-ARRAY": (
        "M-DATA-ARRAY-READBACK",
        "M-DATA-ARRAY-BYPASS",
        "M-DATA-ARRAY-UNINIT",
    ),
    "CK-OPCODE-CLASS": (
        "M-OPCODE-CLASS-READ",
        "M-OPCODE-CLASS-CLEAN",
        "M-OPCODE-CLASS-WRITE",
        "M-OPCODE-CLASS-STASH",
        "M-OPCODE-CLASS-ALL",
    ),
    "CK-REFILL": (
        "M-REFILL-DOWN-DATA",
        "M-REFILL-DOWN-ONCE",
        "M-REFILL-STASH-DATA",
        "M-REFILL-SNOOP-ACK",
        "M-REFILL-CAPACITY",
    ),
    "CK-MEM-REQ": ("M-MEM-REQ-FIELDS", "M-MEM-REQ-HOLD", "M-MEM-REQ-INFLIGHT"),
    "CK-MEM-DAT": (
        "M-MEM-DAT-BEATS",
        "M-MEM-DAT-CHECK",
        "M-MEM-DAT-HOLD",
        "M-MEM-DAT-CONSEC",
    ),
    "CK-MEM-RSP": ("M-MEM-RSP-DATA", "M-MEM-RSP-SETTLE", "M-MEM-RSP-PAIR"),
    "CK-MEM-BYPASS": ("M-MEM-BYPASS-COUNT", "M-MEM-BYPASS-URGENT"),
    "CK-RSP-CHAN": ("M-RSP-CHAN-IDENT", "M-RSP-CHAN-HOLD", "M-RSP-CHAN-AGG"),
    "CK-DAT-CHAN": (
        "M-DAT-CHAN-BEATS",
        "M-DAT-CHAN-CHECK",
        "M-DAT-CHAN-HOLD",
        "M-DAT-CHAN-CONSEC",
    ),
    "CK-SNP-CHAN": (
        "M-SNP-CHAN-ADDR",
        "M-SNP-CHAN-IDENT",
        "M-SNP-CHAN-HOLD",
        "M-SNP-CHAN-MULTI",
    ),
    "CK-SNP-RSP": ("M-SNP-RSP-ACK", "M-SNP-RSP-COMPACK", "M-SNP-RSP-DATA"),
    "CK-COMPLETE": ("M-COMPLETE-FINITE", "M-COMPLETE-NODUP"),
    "CK-L3MISS": ("M-L3MISS-RELATION", "M-L3MISS-MIXED"),
    "CK-SNPMASK": ("M-SNPMASK-FORMULA",),
    "CK-CLK-RST": (
        "M-CLK-RST-VALID-IDLE",
        "M-CLK-RST-RELEASE",
        "M-CLK-RST-VALID-ASYNC",
    ),
    "CK-RST-SWEEP": ("M-RST-SWEEP-GATE", "M-RST-SWEEP-ENTRY"),
    "CK-RST-INFLIGHT": ("M-RST-INFLIGHT-NEW", "M-RST-INFLIGHT-VALID"),
}

#: Non-planned matrix rows kept as gap/out-of-domain (32 total).
#: (matrix_id, checkpoint, status, reason / next action)
GAP_MATRIX_ROWS: tuple[tuple[str, str, str, str], ...] = (
    (
        "M-REQ-DECODE-INTERNAL",
        "CK-REQ-DECODE",
        "gap",
        "内部set/tag与client目录索引无导出端口(OBS-01/02)；需OpenLLC目录合同或独立性质",
    ),
    (
        "M-REQ-ID-FULL",
        "CK-REQ-ID",
        "gap",
        "完整12-bit reqID/id_pool与同时在途上限无独立观测(OBS-03)；需独立CHI合同+受控在途数",
    ),
    (
        "M-REQ-PASS-SEMANTICS",
        "CK-REQ-PASS",
        "gap",
        "顶层io_out_tx_req无homeNID端口，请求侧homeNID=tgtID不可由顶层快照判定(OBS-14)；"
        "下游opcode/size/order/memAttr改写语义仅由RTL推断(OBS-09/O-1)；需独立CHI E.b/"
        "OpenLLC合同或允许的内部不变量检查",
    ),
    (
        "M-REQ-HAZARD-INTERNAL",
        "CK-REQ-HAZARD",
        "gap",
        "pipeInfo/memInfo/respInfo阻塞条件与时刻无导出端口(OBS-04)；需独立微架构合同或不变量检查",
    ),
    (
        "M-REQ-HAZARD-REQID",
        "CK-REQ-HAZARD",
        "out-of-domain",
        "同reqID冲突需>512在途，超出precondition与各表容量；由环境/上层保证不构造",
    ),
    (
        "M-DIR-READ-INTERNAL",
        "CK-DIR-READ",
        "gap",
        "self目录way/meta/replacer无导出端口(OBS-01)；需OpenLLC目录合同或允许的独立性质",
    ),
    (
        "M-DIR-READ-CLIENT-INTERNAL",
        "CK-DIR-READ",
        "gap",
        "client目录way/meta与peer命中判定无导出且单peer配置受限(OBS-02/O-2)；需OpenLLC合同",
    ),
    (
        "M-DIR-UPDATE-META",
        "CK-DIR-UPDATE",
        "gap",
        "目录meta位精确值无导出(OBS-01)；需OpenLLC目录合同或内部不变量检查",
    ),
    (
        "M-DIR-UPDATE-CLIENT",
        "CK-DIR-UPDATE",
        "gap",
        "client目录meta/tag写回无导出且单peer配置受限(OBS-02)；需OpenLLC合同与多peer语义",
    ),
    (
        "M-DATA-ARRAY-INTERNAL",
        "CK-DATA-ARRAY",
        "gap",
        "数据阵列内部内容/写缓冲/读流水无导出端口(OBS-01/02)；需独立合同或允许的持续观察",
    ),
    (
        "M-OPCODE-CLASS-SEMANTICS",
        "CK-OPCODE-CLASS",
        "gap",
        "opcode分类表与动作/响应码仅RTL推断(O-1/O-2)；需独立CHI E.b+OpenLLC动作表",
    ),
    (
        "M-OPCODE-UNKNOWN",
        "CK-OPCODE-UNKNOWN",
        "gap",
        "未分类opcode合法输入域与预期响应无独立合同(O-1/O-2)；不得作为合法激励；需合同确认",
    ),
    (
        "M-REFILL-PRIORITY",
        "CK-REFILL",
        "gap",
        "下游/上游/bypass来源优先级仅RTL推断(OBS-13/O-2)；需OpenLLC/CHI合同确认",
    ),
    (
        "M-REFILL-CANCEL",
        "CK-REFILL",
        "gap",
        "取消条件与终态未独立确认(OBS-13)；需OpenLLC合同确认取消规则与可见后果",
    ),
    (
        "M-REFILL-INTERNAL",
        "CK-REFILL",
        "gap",
        "RefillUnit内部缓冲/beatValids/w_datRsp/w_snpRsp/仲裁无导出(OBS-13)；需不变量或合同",
    ),
    (
        "M-REFILL-FULL",
        "CK-REFILL",
        "gap",
        "16项满时分配拒绝无独立合同且无错误端口(OBS-04/05)；需合同定义容量与超限行为",
    ),
    (
        "M-MEM-REQ-FULL",
        "CK-MEM-REQ",
        "gap",
        "16项满时静默丢弃无独立合同且无错误端口(OBS-04/05)；需合同定义在途上限与超限行为",
    ),
    (
        "M-MEM-DAT-SEMANTICS",
        "CK-MEM-DAT",
        "gap",
        "dataCheck算法与CHI数据通道字段语义仅RTL推断(OBS-09/10)；需CHI数据通道与校验合同",
    ),
    (
        "M-MEM-RSP-UNKNOWN",
        "CK-MEM-RSP",
        "gap",
        "未匹配txnID属合法域外且无反馈端口(OBS-05)；合法响应时序/错误码语义待内存合同(O-5)",
    ),
    (
        "M-MEM-BYPASS-INTERNAL",
        "CK-MEM-BYPASS",
        "gap",
        "内部bypass/fakeRsp路径无导出(OBS-04)；同地址合并/串行期望待OpenLLC/内存合同(O-2/O-5)",
    ),
    (
        "M-RSP-CHAN-FIELDS",
        "CK-RSP-CHAN",
        "gap",
        "响应码与resp/fwdState/dbID/pCrdType语义依赖CHI合同(O-1/OBS-09)；需合同确认",
    ),
    (
        "M-DAT-CHAN-SEMANTICS",
        "CK-DAT-CHAN",
        "gap",
        "dataCheck算法、fwdState编码与opcode截断语义待CHI合同(OBS-09/10)；需合同确认",
    ),
    (
        "M-SNP-CHAN-SEM",
        "CK-SNP-CHAN",
        "gap",
        "snoop opcode[4:0]/fwd语义与强制对齐合法性合同缺失(O-1/OBS-08/OBS-09)；需CHI合同",
    ),
    (
        "M-SNP-RSP-SEM",
        "CK-SNP-RSP",
        "gap",
        "snoop回执opcode 7'h1/7'h2与dataID语义仅RTL推断(O-1)；需CHI合同确认编码与匹配规则",
    ),
    (
        "M-SNP-RSP-UNMATCH",
        "CK-SNP-RSP",
        "out-of-domain",
        "未匹配txnID的上游回执属合法域外，当前不驱动(OBS-05)；由上层/环境保证回执匹配",
    ),
    (
        "M-COMPLETE-OBLIG",
        "CK-COMPLETE",
        "gap",
        "opcode→响应码/义务映射未由独立合同确认(FC-COMPLETE basis open, O-1)；需CHI+OpenLLC义务表",
    ),
    (
        "M-L3MISS-SAMPLE",
        "CK-L3MISS",
        "gap",
        "仅1-bit OR且逐项原因不可见，消费者采样拍与语义未定义(OBS-07/O-6)；需上层消费者书面定义",
    ),
    (
        "M-SNPMASK-SAMPLE",
        "CK-SNPMASK",
        "gap",
        "无valid门控且采样拍/多peer扩展语义未定义(OBS-06/O-6)；需上层消费者定义",
    ),
    (
        "M-CLK-RST-INTERNAL",
        "CK-CLK-RST",
        "gap",
        "内部复位状态无导出端口(OBS-12)，仅经输出valid与后续行为间接观察；需独立复位合同",
    ),
    (
        "M-CLK-RST-ARRAY",
        "CK-CLK-RST",
        "gap",
        "数据阵列内容不复位，复位后未写地址内容未知，不能断言固定值；需合同定义阵列初始化语义",
    ),
    (
        "M-RST-SWEEP-EXACT",
        "CK-RST-SWEEP",
        "gap",
        "resetIdx/resetFinish无导出，sweep精确拍数与首请求保证未独立确认(OBS-12/O-4)；需owner确认",
    ),
    (
        "M-RST-INFLIGHT-CANCEL",
        "CK-RST-INFLIGHT",
        "gap",
        "在途取消/丢弃/保留终态与复位生效沿无独立合同(OBS-05/O-4)；需系统/设计owner书面确认",
    ),
)


# ===========================================================================
# Formal coverage recorder with documented manual-sampling entry points
# ===========================================================================


class SliceCoverage:
    """Instantiate every formal group and sample it from real event snapshots.

    Every group keeps the default ``capture=True`` (formal functional coverage).
    The ``sample_*`` methods expect the exact point-name keys listed in the
    matching ``*_POINTS`` tuple; values are the observed DUT/compare results at
    the documented phase.  Sampling an expected/planned value as if it were a
    DUT observation is the caller's contract violation, not a coverage hit.

    Example (later environment stage, at a real ``io_out_tx_req`` handshake)::

        cov.sample_down_req(
            down_addr_low6=addr & 0x3F,
            down_size=size,
            down_order=order,
            down_req_opcode=opcode,
            backpressure_len=hold_cycles,
            mem_req_inflight=len(inflight),
            mem_req_hold=hold_cycles,
        )
    """

    def __init__(self, instance: str = "slice", run_metadata: Mapping[str, Any] | None = None):
        self.instance = instance
        self.run_metadata = dict(run_metadata) if run_metadata else None
        self.groups: dict[str, Any] = {}
        for definition, suffix in FORMAL_GROUP_DEFS:
            inst = definition.instantiate(
                f"{instance}.{suffix}", run_metadata=self.run_metadata
            )
            self.groups[suffix] = inst

        self.req_hs = self.groups["fg_req_ingress.req_hs"]
        self.req_addr_accept = self.groups["fg_req_ingress.req_addr_accept"]
        self.down_req = self.groups["fg_req_ingress.down_req"]
        self.req_id_alloc = self.groups["fg_req_ingress.req_id_alloc"]
        self.req_id_projection = self.groups["fg_req_ingress.req_id_projection"]
        self.up_identity = self.groups["fg_req_ingress.up_identity"]
        self.hazard = self.groups["fg_req_ingress.hazard"]
        self.dir_lookup = self.groups["fg_cache_lookup.dir_lookup"]
        self.dir_ways_self = self.groups["fg_cache_lookup.dir_ways_self"]
        self.dir_ways_client = self.groups["fg_cache_lookup.dir_ways_client"]
        self.dir_write_conflict = self.groups["fg_cache_lookup.dir_write_conflict"]
        self.dir_update = self.groups["fg_cache_lookup.dir_update"]
        self.dir_writeback_data = self.groups["fg_cache_lookup.dir_writeback_data"]
        self.data_array_read = self.groups["fg_cache_lookup.data_array_read"]
        self.data_array_beats = self.groups["fg_cache_lookup.data_array_beats"]
        self.data_array_uninit = self.groups["fg_cache_lookup.data_array_uninit"]
        self.opcode_class = self.groups["fg_cache_lookup.opcode_class"]
        self.refill_src = self.groups["fg_refill.refill_src"]
        self.refill_beat_order = self.groups["fg_refill.refill_beat_order"]
        self.refill_snoop_ack = self.groups["fg_refill.refill_snoop_ack"]
        self.refill_occ = self.groups["fg_refill.refill_occ"]
        self.mem_dat_beats = self.groups["fg_mem_down.mem_dat_beats"]
        self.mem_dat_hold = self.groups["fg_mem_down.mem_dat_hold"]
        self.mem_dat_accept = self.groups["fg_mem_down.mem_dat_accept"]
        self.mem_rsp = self.groups["fg_mem_down.mem_rsp"]
        self.mem_bypass = self.groups["fg_mem_down.mem_bypass"]
        self.rsp_chan = self.groups["fg_rsp_up.rsp_chan"]
        self.dat_chan_beats = self.groups["fg_rsp_up.dat_chan_beats"]
        self.dat_chan_hold = self.groups["fg_rsp_up.dat_chan_hold"]
        self.dat_chan_accept = self.groups["fg_rsp_up.dat_chan_accept"]
        self.snp_chan = self.groups["fg_rsp_up.snp_chan"]
        self.snp_rsp = self.groups["fg_rsp_up.snp_rsp"]
        self.snp_rsp_data = self.groups["fg_rsp_up.snp_rsp_data"]
        self.complete = self.groups["fg_rsp_up.complete"]
        self.l3miss = self.groups["fg_sideband.l3miss"]
        self.snpmask = self.groups["fg_sideband.snpmask"]
        self.reset = self.groups["fg_reset.reset"]
        self.rst_sweep = self.groups["fg_reset.rst_sweep"]
        self.rst_inflight = self.groups["fg_reset.rst_inflight"]
        self.behavior_matrix = self.groups["behavior_matrix.fg_x_result"]

    def record(self, group: str, **facts: Any) -> None:
        """Sample the observed points for one formal group.

        A scenario may observe only a subset of a group's points on one event.
        Toffee requires every declared point key for each sample, so missing
        points receive an explicit out-of-bin sentinel.  Supplied facts are
        sampled unchanged, and an unobserved point can never count as a hit.
        Unknown group or point names remain hard errors to catch schema drift.
        """
        target = getattr(self, group, None)
        if target is None:
            raise KeyError(f"unknown formal coverage group {group!r}")
        schema = GROUP_POINT_SCHEMAS.get(group)
        if schema is None:
            raise KeyError(f"formal coverage group {group!r} has no point schema")
        unknown = set(facts) - set(schema)
        if unknown:
            raise KeyError(
                f"coverage group {group!r} has unknown point(s): "
                f"{', '.join(sorted(unknown))}"
            )
        sample = {point: _UNOBSERVED_POINT for point in schema}
        sample.update(facts)
        target.sample(sample)

    # -- FG-REQ-INGRESS ----------------------------------------------------
    def sample_req_hs(self, *, req_hs_occ: str, req_hs_hold: int) -> None:
        self.req_hs.sample(
            {"req_hs_occ": req_hs_occ, "req_hs_hold": req_hs_hold}
        )

    def sample_req_addr_accept(self, *, addr_bank: int, addr_set: int) -> None:
        self.req_addr_accept.sample(
            {"addr_bank": addr_bank, "addr_set_band": addr_set}
        )

    def sample_down_req(
        self,
        *,
        down_addr_low6: int,
        down_size: int,
        down_order: int,
        down_req_opcode: int,
        backpressure_len: int,
        mem_req_inflight: int,
        mem_req_hold: int,
    ) -> None:
        self.down_req.sample(
            {
                "down_addr_low6": down_addr_low6,
                "down_size": down_size,
                "down_order": down_order,
                "down_req_opcode": down_req_opcode,
                "backpressure_len": backpressure_len,
                "mem_req_inflight": mem_req_inflight,
                "mem_req_hold": mem_req_hold,
            }
        )

    def sample_req_id_alloc(
        self, *, req_id_bank: int, req_id_pool: int, req_id_phase: str
    ) -> None:
        self.req_id_alloc.sample(
            {
                "req_id_bank": req_id_bank,
                "req_id_pool": req_id_pool,
                "req_id_phase": req_id_phase,
            }
        )

    def sample_req_id_projection(self, *, req_id_projection: str) -> None:
        self.req_id_projection.sample({"req_id_projection": req_id_projection})

    def sample_up_identity(self, *, up_identity_match: int) -> None:
        self.up_identity.sample({"up_identity_match": up_identity_match})

    def sample_hazard(self, *, hazard_kind: str) -> None:
        self.hazard.sample({"hazard_kind": hazard_kind})

    # -- FG-CACHE-LOOKUP ---------------------------------------------------
    def sample_dir_lookup(self, *, dir_lookup: str) -> None:
        self.dir_lookup.sample({"dir_lookup": dir_lookup})

    def sample_self_capacity(self, *, self_capacity: str) -> None:
        self.dir_ways_self.sample({"self_capacity": self_capacity})

    def sample_client_capacity(self, *, client_capacity: str) -> None:
        self.dir_ways_client.sample({"client_capacity": client_capacity})

    def sample_dir_write_conflict(self, *, dir_read_conflict: str) -> None:
        self.dir_write_conflict.sample({"dir_read_conflict": dir_read_conflict})

    def sample_dir_update(self, *, dir_update: str) -> None:
        self.dir_update.sample({"dir_update": dir_update})

    def sample_dir_writeback_data(self, *, down_dat_bytes: int) -> None:
        self.dir_writeback_data.sample({"down_dat_bytes": down_dat_bytes})

    def sample_data_array_read(self, *, data_read_delay: str) -> None:
        self.data_array_read.sample({"data_read_delay": data_read_delay})

    def sample_data_array_beats(self, *, data_readback_beat: int) -> None:
        self.data_array_beats.sample({"data_readback_beat": data_readback_beat})

    def sample_data_array_uninit(self, *, data_uninit: str) -> None:
        self.data_array_uninit.sample({"data_uninit": data_uninit})

    def sample_opcode_class(self, *, opcode: int, opcode_family: str) -> None:
        self.opcode_class.sample(
            {"opcode": opcode, "opcode_family": opcode_family}
        )

    # -- FG-REFILL ---------------------------------------------------------
    def sample_refill_src(self, *, refill_src: str) -> None:
        self.refill_src.sample({"refill_src": refill_src})

    def sample_refill_beat_order(self, *, refill_beat_order: str) -> None:
        self.refill_beat_order.sample({"refill_beat_order": refill_beat_order})

    def sample_refill_snoop_ack(self, *, snoop_ack_before_delivery: int) -> None:
        self.refill_snoop_ack.sample(
            {"snoop_ack_before_delivery": snoop_ack_before_delivery}
        )

    def sample_refill_occ(self, *, refill_occ: int) -> None:
        self.refill_occ.sample({"refill_occ": refill_occ})

    # -- FG-MEM-DOWN -------------------------------------------------------
    def sample_mem_dat_beats(
        self, *, out_dat_beats: int, out_dat_check: int
    ) -> None:
        self.mem_dat_beats.sample(
            {"out_dat_beats": out_dat_beats, "out_dat_check": out_dat_check}
        )

    def sample_mem_dat_hold(self, *, out_dat_hold: str) -> None:
        self.mem_dat_hold.sample({"out_dat_hold": out_dat_hold})

    def sample_mem_dat_accept(self, *, out_dat_accept: str) -> None:
        self.mem_dat_accept.sample({"out_dat_accept": out_dat_accept})

    def sample_mem_rsp(
        self,
        *,
        mem_rsp: str,
        mem_rsp_interleave: int,
        mem_rsp_delay: int,
    ) -> None:
        self.mem_rsp.sample(
            {
                "mem_rsp": mem_rsp,
                "mem_rsp_interleave": mem_rsp_interleave,
                "mem_rsp_delay": mem_rsp_delay,
            }
        )

    def sample_mem_bypass(self, *, mem_bypass: str) -> None:
        self.mem_bypass.sample({"mem_bypass": mem_bypass})

    # -- FG-RSP-UP ---------------------------------------------------------
    def sample_rsp_chan(
        self, *, rsp_chan: int, rsp_chan_hold: int, rsp_chan_agg: int
    ) -> None:
        self.rsp_chan.sample(
            {
                "rsp_chan": rsp_chan,
                "rsp_chan_hold": rsp_chan_hold,
                "rsp_chan_agg": rsp_chan_agg,
            }
        )

    def sample_dat_chan_beats(
        self, *, in_dat_beats: int, in_dat_check: int
    ) -> None:
        self.dat_chan_beats.sample(
            {"in_dat_beats": in_dat_beats, "in_dat_check": in_dat_check}
        )

    def sample_dat_chan_hold(self, *, in_dat_hold: str) -> None:
        self.dat_chan_hold.sample({"in_dat_hold": in_dat_hold})

    def sample_dat_chan_accept(self, *, in_dat_accept: str) -> None:
        self.dat_chan_accept.sample({"in_dat_accept": in_dat_accept})

    def sample_snp_chan(
        self,
        *,
        snoop_addr_low3: int,
        snp_chan: str,
        snp_chan_hold: int,
        snp_chan_burst: int,
    ) -> None:
        self.snp_chan.sample(
            {
                "snoop_addr_low3": snoop_addr_low3,
                "snp_chan": snp_chan,
                "snp_chan_hold": snp_chan_hold,
                "snp_chan_burst": snp_chan_burst,
            }
        )

    def sample_snp_rsp(self, *, snp_rsp: int) -> None:
        self.snp_rsp.sample({"snp_rsp": snp_rsp})

    def sample_snp_rsp_data(self, *, snp_rsp_data: str) -> None:
        self.snp_rsp_data.sample({"snp_rsp_data": snp_rsp_data})

    def sample_complete(
        self,
        *,
        complete_finite: int,
        complete_no_orphan: int,
        complete_no_dup: int,
    ) -> None:
        self.complete.sample(
            {
                "complete_finite": complete_finite,
                "complete_no_orphan": complete_no_orphan,
                "complete_no_dup": complete_no_dup,
            }
        )

    # -- FG-SIDEBAND -------------------------------------------------------
    def sample_l3miss(self, *, l3miss: str) -> None:
        self.l3miss.sample({"l3miss": l3miss})

    def sample_snpmask(self, *, snpmask: str) -> None:
        self.snpmask.sample({"snpmask": snpmask})

    # -- FG-RESET ----------------------------------------------------------
    def sample_reset(self, *, reset: str) -> None:
        self.reset.sample({"reset": reset})

    def sample_rst_sweep(self, *, rst_sweep: str) -> None:
        self.rst_sweep.sample({"rst_sweep": rst_sweep})

    def sample_rst_inflight(self, *, rst_inflight: str) -> None:
        self.rst_inflight.sample({"rst_inflight": rst_inflight})

    # -- Verification section 1.2 cross -----------------------------------
    def sample_behavior_cell(self, *, fg_family: str, result_domain: str) -> None:
        """Record one observed FG x result-domain cell at a real comparison.

        Call only after the corresponding planned matrix unit was actually
        compared on the real DUT (never from a scenario name or planned tag).
        """
        self.behavior_matrix.sample(
            {"fg_family": fg_family, "result_domain": result_domain}
        )


# ===========================================================================
# Consistency self-check (metadata-level; does not prove hardware behavior)
# ===========================================================================


def assert_model_consistency() -> None:
    """Check that the coverage model stays aligned with the specifications.

    Verifies:
      * every checkpoint that owns planned matrix rows has a formal association;
      * the only gap-only checkpoint is CK-OPCODE-UNKNOWN and it stays unclaimed;
      * all 25 checkpoints, 56 scenarios and 107 matrix rows are accounted for;
      * the behavior cross includes exactly the 27 planned FG x result cells.
    """
    all_cks = set(CK_COVERAGE_ASSOCIATIONS) | set(GAP_ONLY_CKS)
    assert len(all_cks) == 25, f"expected 25 checkpoints, got {len(all_cks)}"

    planned_cks = {ck for ck, rows in PLANNED_MATRIX_ROWS.items() if rows}
    missing = planned_cks - set(CK_COVERAGE_ASSOCIATIONS)
    assert not missing, f"planned checkpoints without coverage association: {missing}"
    assert set(CK_COVERAGE_ASSOCIATIONS) == planned_cks, (
        "CK_COVERAGE_ASSOCIATIONS must match checkpoints with planned rows: "
        f"{set(CK_COVERAGE_ASSOCIATIONS) ^ planned_cks}"
    )

    assert set(GAP_ONLY_CKS) == {"CK-OPCODE-UNKNOWN"}
    assert "CK-OPCODE-UNKNOWN" not in CK_COVERAGE_ASSOCIATIONS
    assert "CK-OPCODE-UNKNOWN" not in PLANNED_MATRIX_ROWS

    # Every CK has at least one scenario.
    scenario_total = 0
    for ck in all_cks:
        scenarios = CK_SCENARIOS.get(ck, ())
        assert scenarios, f"checkpoint {ck} has no declared scenario"
        scenario_total += len(scenarios)
    assert scenario_total == 56, f"expected 56 scenarios, got {scenario_total}"

    # Matrix accounting: 75 planned + 32 gap/out-of-domain = 107 rows.
    planned_ids = [row for rows in PLANNED_MATRIX_ROWS.values() for row in rows]
    gap_ids = [row[0] for row in GAP_MATRIX_ROWS]
    assert len(planned_ids) == 75, f"expected 75 planned rows, got {len(planned_ids)}"
    assert len(gap_ids) == 32, f"expected 32 gap rows, got {len(gap_ids)}"
    assert len(set(planned_ids)) == 75, "duplicate planned matrix row"
    assert len(set(gap_ids)) == 32, "duplicate gap matrix row"
    assert not (set(planned_ids) & set(gap_ids)), "row both planned and gap"
    assert len(planned_ids) + len(gap_ids) == 107

    # Every CK that owns planned rows must map to a declared group point name.
    declared_points = {
        name
        for name, _ in (
            ("req_hs_occ", "REQ_HS"),
            ("req_hs_hold", "REQ_HS"),
            ("addr_bank", "REQ_ADDR_ACCEPT"),
            ("addr_set_band", "REQ_ADDR_ACCEPT"),
            ("down_addr_low6", "DOWN_REQ"),
            ("down_size", "DOWN_REQ"),
            ("down_order", "DOWN_REQ"),
            ("down_req_opcode", "DOWN_REQ"),
            ("backpressure_len", "DOWN_REQ"),
            ("mem_req_inflight", "DOWN_REQ"),
            ("mem_req_hold", "DOWN_REQ"),
            ("req_id_bank", "REQ_ID_ALLOC"),
            ("req_id_pool", "REQ_ID_ALLOC"),
            ("req_id_phase", "REQ_ID_ALLOC"),
            ("req_id_projection", "REQ_ID_PROJECTION"),
            ("up_identity_match", "UP_IDENTITY"),
            ("hazard_kind", "HAZARD"),
            ("dir_lookup", "DIR_LOOKUP"),
            ("self_capacity", "DIR_WAYS_SELF"),
            ("client_capacity", "DIR_WAYS_CLIENT"),
            ("dir_read_conflict", "DIR_WRITE_CONFLICT"),
            ("dir_update", "DIR_UPDATE"),
            ("down_dat_bytes", "DIR_WRITEBACK_DATA"),
            ("data_read_delay", "DATA_ARRAY_READ"),
            ("data_readback_beat", "DATA_ARRAY_BEATS"),
            ("data_uninit", "DATA_ARRAY_UNINIT"),
            ("opcode", "OPCODE_CLASS"),
            ("opcode_family", "OPCODE_CLASS"),
            ("refill_src", "REFILL_SRC"),
            ("refill_beat_order", "REFILL_BEAT_ORDER"),
            ("snoop_ack_before_delivery", "REFILL_SNOOP_ACK"),
            ("refill_occ", "REFILL_OCC"),
            ("out_dat_beats", "MEM_DAT_BEATS"),
            ("out_dat_check", "MEM_DAT_BEATS"),
            ("out_dat_hold", "MEM_DAT_HOLD"),
            ("out_dat_accept", "MEM_DAT_ACCEPT"),
            ("mem_rsp", "MEM_RSP"),
            ("mem_rsp_interleave", "MEM_RSP"),
            ("mem_rsp_delay", "MEM_RSP"),
            ("mem_bypass", "MEM_BYPASS"),
            ("rsp_chan", "RSP_CHAN"),
            ("rsp_chan_hold", "RSP_CHAN"),
            ("rsp_chan_agg", "RSP_CHAN"),
            ("in_dat_beats", "DAT_CHAN_BEATS"),
            ("in_dat_check", "DAT_CHAN_BEATS"),
            ("in_dat_hold", "DAT_CHAN_HOLD"),
            ("in_dat_accept", "DAT_CHAN_ACCEPT"),
            ("snoop_addr_low3", "SNP_CHAN"),
            ("snp_chan", "SNP_CHAN"),
            ("snp_chan_hold", "SNP_CHAN"),
            ("snp_chan_burst", "SNP_CHAN"),
            ("snp_rsp", "SNP_RSP"),
            ("snp_rsp_data", "SNP_RSP_DATA"),
            ("complete_finite", "COMPLETE"),
            ("complete_no_orphan", "COMPLETE"),
            ("complete_no_dup", "COMPLETE"),
            ("l3miss", "L3MISS"),
            ("snpmask", "SNPMASK"),
            ("reset", "RESET"),
            ("rst_sweep", "RST_SWEEP"),
            ("rst_inflight", "RST_INFLIGHT"),
        )
    }
    for ck, points in CK_COVERAGE_ASSOCIATIONS.items():
        assert points, f"{ck} has empty coverage association"
        assert set(points) <= declared_points, (
            f"{ck} references undeclared point names: {set(points) - declared_points}"
        )

    # Section 1.2 cross: 7 FG, 4 result domains, 27 included planned cells.
    fg_names = {fg for fg, _ in _BEHAVIOR_INCLUDE}
    domain_names = {dom for _, dom in _BEHAVIOR_INCLUDE}
    assert len(fg_names) == 7, f"expected 7 FGs in cross, got {fg_names}"
    assert len(domain_names) == 4, f"expected 4 result domains, got {domain_names}"
    assert len(_BEHAVIOR_INCLUDE) == 27
    assert len(set(_BEHAVIOR_INCLUDE)) == 27


def coverage_definition_summary() -> dict[str, Any]:
    """Return declared counts for review/logging (not runtime hit evidence)."""
    point_count = 0
    cross_count = 0
    for definition, _suffix in FORMAL_GROUP_DEFS:
        points = getattr(definition, "points", ())
        crosses = getattr(definition, "crosses", ())
        point_count += len(points)
        cross_count += len(crosses)
    return {
        "formal_groups": len(FORMAL_GROUP_DEFS),
        "cover_points": point_count,
        "crosses": cross_count,
        "checkpoints": len(CK_COVERAGE_ASSOCIATIONS) + len(GAP_ONLY_CKS),
        "checkpoints_with_formal_association": len(CK_COVERAGE_ASSOCIATIONS),
        "gap_only_checkpoints": list(GAP_ONLY_CKS),
        "planned_matrix_rows": sum(len(v) for v in PLANNED_MATRIX_ROWS.values()),
        "gap_matrix_rows": len(GAP_MATRIX_ROWS),
        "scenarios": sum(len(v) for v in CK_SCENARIOS.values()),
        "behavior_cross_cells": len(_BEHAVIOR_INCLUDE),
        "default_goal": 100.0,
    }
