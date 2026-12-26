"""Functional coverage for MissTrack (current public-9b0eeb0a5 RTL interface).

Coverage points are reached-event counters sampled on real DUT stimulus/observed
outputs. They never imply correctness; comparisons are performed separately via
ut_check in the real tests. Each CoverPointDef description starts with the
associated checkpoint IDs so coverage stays traceable to the design contract.
"""
from __future__ import annotations

from toffee import Bin, CoverGroupDef, CoverPointDef

_NA = Bin.ignore(Bin.values("na"))


QUERY_DEFINITION = CoverGroupDef(
    "query",
    (
        CoverPointDef(
            "query_unique",
            {"hit": Bin.values("unique_hit"), "na": _NA},
            description="[CK-QUERY-UNIQUE] S0 唯一 src_vline 匹配后下一拍真实采样的 io_spec 结果分类。",
        ),
        CoverPointDef(
            "query_miss",
            {"empty": Bin.values("empty_miss"), "other": Bin.values("other_miss"), "na": _NA},
            description="[CK-QUERY-MISS] 空表或仅有其他行时 S0 查询下一拍的候选观察。",
        ),
        CoverPointDef(
            "query_multi",
            {"multi": Bin.values("multi_candidate"), "na": _NA},
            description="[CK-QUERY-MULTI] 两条同 src_vline 不同 way_index 匹配时的候选输出观察。",
        ),
        CoverPointDef(
            "query_bubble",
            {"idle": Bin.values("bubble_zero"), "resume": Bin.values("resume_after_bubble"), "na": _NA},
            description="[CK-QUERY-BUBBLE] s0_valid=0 气泡下一拍为 0 及恢复查询观察。",
        ),
        CoverPointDef(
            "lane",
            {"0": Bin.values(0), "1": Bin.values(1), "2": Bin.values(2), "na": _NA},
            description="[CK-LANES] 3 条 lane 各自 S0/S2 独立输出观察的 lane 编号。",
        ),
        CoverPointDef(
            "reset",
            {"spec": Bin.values("reset_spec"), "table": Bin.values("reset_table"), "na": _NA},
            description="[CK-RESET] 复位后候选输出与旧表项清除的查询观察。",
        ),
    ),
    description="MissTrack 查询行为覆盖组：采样真实 DUT 公开 io_spec_<0..2>。",
)


EVENTS_DEFINITION = CoverGroupDef(
    "events",
    (
        CoverPointDef(
            "install",
            {"single": Bin.values("install_single"), "multi": Bin.values("install_multi"), "na": _NA},
            description="[CK-INSTALL] 单 bit way 安装命中与多 bit way 安装忽略的后续查询观察。",
        ),
        CoverPointDef(
            "install_inv",
            {"suppressed": Bin.values("install_inv_suppressed"),
             "allowed": Bin.values("install_inv_allowed"), "na": _NA},
            description="[CK-INSTALL-INV] 同拍 install+invalidate 的抑制/不重叠允许观察。",
        ),
        CoverPointDef(
            "s2train",
            {"basic": Bin.values("train_basic"), "multi": Bin.values("train_multi"),
             "suppressed": Bin.values("train_suppressed"), "na": _NA},
            description="[CK-S2TRAIN] S2 训练成功、多 bit 忽略与跨拍/当前抑制观察。",
        ),
        CoverPointDef(
            "way_encode",
            {"w0": Bin.values("way0"), "w1": Bin.values("way1"), "w2": Bin.values("way2"),
             "w3": Bin.values("way3"), "multi": Bin.values("way_multi"), "na": _NA},
            description="[CK-WAY-ENCODE] 单 bit way_index 编码/失效解码及多 bit 负对照观察。",
        ),
        CoverPointDef(
            "event_merge",
            {"same_key": Bin.values("merge_same_key"),
             "existing_update": Bin.values("merge_existing_update"), "na": _NA},
            description="[CK-EVENT-MERGE] 同 {idx,way_index} 合并与更新既有表项 src_vline 的后续查询观察。",
        ),
        CoverPointDef(
            "event_arb",
            {"one_insert": Bin.values("arb_one_insert"), "drop": Bin.values("arb_drop"), "na": _NA},
            description="[CK-EVENT-ARB] 单插入端口只写一个键、未授权事件丢弃的查询观察。",
        ),
        CoverPointDef(
            "arb_order",
            {"rotate": Bin.values("arb_rotate"), "na": _NA},
            description="[CK-ARB-ORDER] 已知 lastGrant 下连续多事件轮转授权的查询观察。",
        ),
    ),
    description="MissTrack 事件与仲裁行为覆盖组：采样真实 DUT 驱动后的表行为查询与事件分类。",
)


MAINTENANCE_DEFINITION = CoverGroupDef(
    "maintenance",
    (
        CoverPointDef(
            "invalidate",
            {"hit": Bin.values("invalidate_hit"), "miss": Bin.values("invalidate_miss"), "na": _NA},
            description="[CK-INVALIDATE] invalidate 命中 idx+way 清除与不重叠保留的查询观察。",
        ),
        CoverPointDef(
            "clear",
            {"suppress": Bin.values("clear_suppressed"), "empty": Bin.values("clear_empty"),
             "no_insert": Bin.values("clear_no_insert"), "na": _NA},
            description="[CK-CLEAR] clear 当拍输出压制、清空表与同拍事件不写入观察。",
        ),
        CoverPointDef(
            "clear_supp",
            {"suppressed": Bin.values("clear_next_train_suppressed"),
             "control": Bin.values("clear_next_train_control"), "na": _NA},
            description="[CK-CLEAR-SUPP] clear 下一拍 S2 训练抑制与无 clear 对照组观察。",
        ),
    ),
    description="MissTrack 维护行为覆盖组：采样真实 DUT invalidate/clear 刺激后的观察。",
)


TABLE_DEFINITION = CoverGroupDef(
    "table",
    (
        CoverPointDef(
            "index",
            {"low": Bin.values("index_low"), "xor": Bin.values("index_xor"), "na": _NA},
            description="[CK-INDEX] 低位与高位 XOR 索引地址的安装/查询/失效观察。",
        ),
        CoverPointDef(
            "replace",
            {"empty": Bin.values("replace_empty"), "full": Bin.values("replace_full"),
             "ptr_reset": Bin.values("replace_ptr_reset"), "na": _NA},
            description="[CK-REPLACE] 空槽优先、满表 nextVictim 轮转与 clear 重置指针的查询观察。",
        ),
    ),
    description="MissTrack 表索引与替换行为覆盖组：采样真实 DUT 表行为查询观察。",
)


class MissTrackCoverage:
    """Formal coverage groups sampled by the real env on public DUT observations."""

    def __init__(self) -> None:
        self.query = QUERY_DEFINITION.instantiate("miss_track.query")
        self.events = EVENTS_DEFINITION.instantiate("miss_track.events")
        self.maintenance = MAINTENANCE_DEFINITION.instantiate("miss_track.maintenance")
        self.table = TABLE_DEFINITION.instantiate("miss_track.table")

    def sample_query(self, **values) -> None:
        sample = {name: "na" for name in
                  ("query_unique", "query_miss", "query_multi", "query_bubble", "lane", "reset")}
        sample.update(values)
        self.query.sample(sample, details=False)

    def sample_events(self, **values) -> None:
        sample = {name: "na" for name in
                  ("install", "install_inv", "s2train", "way_encode",
                   "event_merge", "event_arb", "arb_order")}
        sample.update(values)
        self.events.sample(sample, details=False)

    def sample_maintenance(self, **values) -> None:
        sample = {name: "na" for name in ("invalidate", "clear", "clear_supp")}
        sample.update(values)
        self.maintenance.sample(sample, details=False)

    def sample_table(self, **values) -> None:
        sample = {name: "na" for name in ("index", "replace")}
        sample.update(values)
        self.table.sample(sample, details=False)
