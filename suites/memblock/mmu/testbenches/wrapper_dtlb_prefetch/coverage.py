"""Functional coverage model for TlbStorageWrapper_3.

The formal groups cover the confirmed checkpoints that have planned units in
ut_project/docs/spec/design/TlbStorageWrapper_3.md and
ut_project/docs/spec/verification/TlbStorageWrapper_3.md:

- CK-COLD      -> cold_start
- CK-SECTOR    -> sector_hit
- CK-ID        -> identity_match
- CK-PAGE      -> page_match
- CK-CLEAR     -> sfence_clear
- CK-COLLISION -> read_write_collision
- CK-REPLACE   -> replace_visibility
- CK-IFACE     -> interface_timing
- CK-RESET     -> reset_behavior

Deferred checkpoints (CK-VICTIM, CK-FIELDS, CK-MULTIHIT, CK-PFCLEAR and
CK-S2X) have no independent oracle yet and intentionally have no formal
coverage groups.

Sampling is transaction based. The environment/monitor must capture the DUT
response snapshot, classify the request history, and call the matching
TlbStorageCoverage.sample_* entry on the same consumer path as the response
comparison. Only valid response cycles (or explicitly tracked bubble/reset
cycles for CK-COLD, CK-IFACE and CK-RESET) are sampled; invalid response
cycles are never counted.
"""

from toffee import Bin, CoverGroupDef, CoverPointDef, CrossDef


COLD_START = CoverGroupDef(
    "cold_start",
    (
        CoverPointDef(
            "port",
            {
                "port0": Bin.values(0),
                "port1": Bin.values(1),
                "port2": Bin.values(2),
            },
            description="[CK-COLD] 冷启动有效读响应所属读路；在 io_r_req_x_valid 采入后的下一拍响应比较后采样",
        ),
        CoverPointDef(
            "cold_case",
            {
                "single_port0_miss": Bin.values(0),
                "single_port1_miss": Bin.values(1),
                "single_port2_miss": Bin.values(2),
                "concurrent_3port_miss": Bin.values(3),
                "bubble_not_consumed": Bin.values(4),
                "reset_control_miss": Bin.values(5),
            },
            description="[CK-COLD] 复位后空表逐路/三路并发 miss、空泡不消费旧 hit 与复位前命中对照；按请求历史限定有效响应",
        ),
    ),
    description="FC-COLD 冷启动查询覆盖（CK-COLD，S-COLD）。",
)


SECTOR_HIT = CoverGroupDef(
    "sector_hit",
    (
        CoverPointDef(
            "port",
            {
                "port0": Bin.values(0),
                "port1": Bin.values(1),
                "port2": Bin.values(2),
            },
            description="[CK-SECTOR] 子页查询所属读路；在请求上升沿采入后的下一拍响应比较后采样",
        ),
        CoverPointDef(
            "subpage",
            {
                "subpage0": Bin.values(0),
                "subpage1": Bin.values(1),
                "subpage2": Bin.values(2),
                "subpage3": Bin.values(3),
                "subpage4": Bin.values(4),
                "subpage5": Bin.values(5),
                "subpage6": Bin.values(6),
                "subpage7": Bin.values(7),
            },
            description="[CK-SECTOR] 查询 VPN 的子页索引 VPN[2:0] 与 valididx 匹配维度；在子页命中/失配比较后采样",
        ),
        CoverPointDef(
            "result",
            {
                "miss": Bin.values(0),
                "hit": Bin.values(1),
            },
            description="[CK-SECTOR] 子页查询的 hit 结果；hit=1 时同时比较 ppn_0 的 entry ppn 与 ppn_low 拼接",
        ),
        CoverPointDef(
            "concurrency",
            {
                "single": Bin.values(0),
                "same_page": Bin.values(1),
                "diff_page": Bin.values(2),
            },
            description="[CK-SECTOR] 单路、同页多路并发与异页多路并发查询形态；按各参与读路逐路比较后采样",
        ),
    ),
    (
        CrossDef(
            "subpage_x_result",
            ("subpage", "result"),
            description="[CK-SECTOR] 8 个子页 × 命中/失配组合，核对 valididx 与 ppn_low 选择",
        ),
        CrossDef(
            "port_x_result",
            ("port", "result"),
            description="[CK-SECTOR] 三读路轮转 × 命中/失配组合",
        ),
        CrossDef(
            "concurrency_x_port",
            ("concurrency", "port"),
            description="[CK-SECTOR] 单路/同页/异页并发 × 三读路无串扰组合",
        ),
    ),
    description="FC-SECTOR 子页命中与 PPN 拼接覆盖（CK-SECTOR，S-SECTOR）。",
)


IDENTITY_MATCH = CoverGroupDef(
    "identity_match",
    (
        CoverPointDef(
            "port",
            {
                "port0": Bin.values(0),
                "port1": Bin.values(1),
                "port2": Bin.values(2),
            },
            description="[CK-ID] 身份匹配查询所属读路；在请求上升沿采入后的下一拍 hit 比较后采样",
        ),
        CoverPointDef(
            "global_flag",
            {
                "nonglobal": Bin.values(0),
                "global": Bin.values(1),
            },
            description="[CK-ID] 条目 perm_g 类别：非全局项或全局项",
        ),
        CoverPointDef(
            "id_axis",
            {
                "asid": Bin.values(0),
                "vmid": Bin.values(1),
            },
            description="[CK-ID] 本次查询变动的身份维度：ASID 或 VMID",
        ),
        CoverPointDef(
            "id_match",
            {
                "mismatch": Bin.values(0),
                "match": Bin.values(1),
            },
            description="[CK-ID] 身份变化后查询 hit 结果；与独立身份模型比较后采样",
        ),
        CoverPointDef(
            "s2xlate_class",
            {
                "zero": Bin.values(0),
                "nonzero": Bin.values(1),
            },
            description="[CK-ID] 查询模式的 s2xlate 类别；非零模式核对 VMID",
        ),
        CoverPointDef(
            "identity_case",
            {
                "nonglobal_asid_match": Bin.values(0),
                "nonglobal_asid_mismatch": Bin.values(1),
                "nonglobal_vmid_match": Bin.values(2),
                "nonglobal_vmid_mismatch": Bin.values(3),
                "global_asid_exempt": Bin.values(4),
                "global_vmid_match": Bin.values(5),
                "global_vmid_mismatch": Bin.values(6),
            },
            description="[CK-ID] 全局/非全局 × ASID/VMID 正例与负对照，含全局 ASID 豁免",
        ),
    ),
    (
        CrossDef(
            "global_x_axis",
            ("global_flag", "id_axis"),
            description="[CK-ID] 全局/非全局 × ASID/VMID 四类交叉",
        ),
        CrossDef(
            "axis_x_match",
            ("id_axis", "id_match"),
            description="[CK-ID] ASID/VMID × 命中/失配正负对照",
        ),
    ),
    description="FC-ID 身份匹配覆盖（CK-ID，S-ID）。",
)


PAGE_MATCH = CoverGroupDef(
    "page_match",
    (
        CoverPointDef(
            "port",
            {
                "port0": Bin.values(0),
                "port1": Bin.values(1),
                "port2": Bin.values(2),
            },
            description="[CK-PAGE] 大页/零级页查询所属读路；在请求上升沿采入后的下一拍响应比较后采样",
        ),
        CoverPointDef(
            "level",
            {
                "level0": Bin.values(0),
                "level1": Bin.values(1),
                "level2": Bin.values(2),
                "level3": Bin.values(3),
            },
            description="[CK-PAGE] 条目 level 维度：0/1/2/3 四级",
        ),
        CoverPointDef(
            "n_flag",
            {
                "n0": Bin.values(0),
                "n1": Bin.values(1),
            },
            description="[CK-PAGE] 零级条目 N 标志：N=0 不替换低 4 位，N=1 按读 VPN 低 4 位替换",
        ),
        CoverPointDef(
            "level_boundary",
            {
                "l0_hit": Bin.values(0),
                "l0_miss": Bin.values(1),
                "l1_inside": Bin.values(2),
                "l1_outside": Bin.values(3),
                "l2_inside": Bin.values(4),
                "l2_outside": Bin.values(5),
                "l3_inside": Bin.values(6),
                "l3_outside": Bin.values(7),
            },
            description="[CK-PAGE] 各级 level 的边界内命中与边界外失配；比较 hit 与 PPN 低位替换结果后采样",
        ),
        CoverPointDef(
            "edge_case",
            {
                "normal": Bin.values(0),
                "last_page_hit": Bin.values(1),
                "last_page_miss": Bin.values(2),
                "adjacent_page_hit": Bin.values(3),
                "adjacent_page_miss": Bin.values(4),
            },
            description="[CK-PAGE] 末页与相邻页在各自大页边界内的命中及边界外的失配",
        ),
    ),
    description="FC-PAGE 大页与 N 覆盖（CK-PAGE，S-PAGE）。",
)


SFENCE_CLEAR = CoverGroupDef(
    "sfence_clear",
    (
        CoverPointDef(
            "port",
            {
                "port0": Bin.values(0),
                "port1": Bin.values(1),
                "port2": Bin.values(2),
            },
            description="[CK-CLEAR] 普通全局 sfence 相关查询所属读路；按请求 valid 历史与上升沿采样比较后采样",
        ),
        CoverPointDef(
            "clear_case",
            {
                "before_fence_hit": Bin.values(0),
                "after_fence_miss": Bin.values(1),
                "same_cycle_read": Bin.values(2),
                "reset_rewrite_recover": Bin.values(3),
            },
            description="[CK-CLEAR] 已命中、沿后新读失配、同拍旧读按采样历史与复位重写恢复",
        ),
    ),
    description="FC-CLEAR 冲刷与恢复覆盖（CK-CLEAR，S-CLEAR）。",
)


READ_WRITE_COLLISION = CoverGroupDef(
    "read_write_collision",
    (
        CoverPointDef(
            "port",
            {
                "port0": Bin.values(0),
                "port1": Bin.values(1),
                "port2": Bin.values(2),
            },
            description="[CK-COLLISION] 同拍读写竞争中的参与读路；同拍与后续拍逐路比较后采样",
        ),
        CoverPointDef(
            "collision_case",
            {
                "same_way_same_cycle_old_excluded": Bin.values(0),
                "same_way_next_read_new_value": Bin.values(1),
                "other_way_existing_undisturbed": Bin.values(2),
                "cross_port_concurrent_no_crosstalk": Bin.values(3),
            },
            description="[CK-COLLISION] 同路同拍旧目标排除、后续读新值、异路不扰动与跨路并发无串扰",
        ),
    ),
    (
        CrossDef(
            "port_x_collision_case",
            ("port", "collision_case"),
            description="[CK-COLLISION] 三读路 × 同路/异路/跨路竞争组合",
        ),
    ),
    description="FC-COLLISION 同拍读写竞争覆盖（CK-COLLISION，S-COLLISION）。",
)


REPLACE_VISIBILITY = CoverGroupDef(
    "replace_visibility",
    (
        CoverPointDef(
            "port",
            {
                "port0": Bin.values(0),
                "port1": Bin.values(1),
                "port2": Bin.values(2),
            },
            description="[CK-REPLACE] 写后重查所属读路；在请求上升沿采入后的下一拍响应比较后采样",
        ),
        CoverPointDef(
            "replace_case",
            {
                "interval_write": Bin.values(0),
                "continuous_write": Bin.values(1),
                "full_table": Bin.values(2),
            },
            description="[CK-REPLACE] 间隔写、连续写与满表替换三种写入历史",
        ),
        CoverPointDef(
            "last_write_visible",
            {
                "hit": Bin.values(1),
            },
            description="[CK-REPLACE] 最后一次合法写重查命中；旧键命中组合因替换树未确认不列为正式 bin",
        ),
    ),
    description="FC-REPLACE 替换可见性覆盖（CK-REPLACE，S-REPLACE）。",
)


INTERFACE_TIMING = CoverGroupDef(
    "interface_timing",
    (
        CoverPointDef(
            "port",
            {
                "port0": Bin.values(0),
                "port1": Bin.values(1),
                "port2": Bin.values(2),
            },
            description="[CK-IFACE] 单拍/连续/空泡请求所属读路；逐拍按固定一拍延迟配对比较后采样",
        ),
        CoverPointDef(
            "iface_case",
            {
                "single_request": Bin.values(0),
                "consecutive_request": Bin.values(1),
                "bubble_gap": Bin.values(2),
            },
            description="[CK-IFACE] 单拍请求、连续请求与空泡拍；无响应 valid/backpressure 由接口核对确认",
        ),
    ),
    (
        CrossDef(
            "port_x_iface_case",
            ("port", "iface_case"),
            description="[CK-IFACE] 三读路 × 单拍/连续/空泡请求配对",
        ),
    ),
    description="FC-IFACE 读接口时序覆盖（CK-IFACE，S-IFACE）。",
)


RESET_BEHAVIOR = CoverGroupDef(
    "reset_behavior",
    (
        CoverPointDef(
            "port",
            {
                "port0": Bin.values(0),
                "port1": Bin.values(1),
                "port2": Bin.values(2),
            },
            description="[CK-RESET] 复位相关查询所属读路；按复位沿与请求历史比较后采样",
        ),
        CoverPointDef(
            "reset_case",
            {
                "clear_after_write": Bin.values(0),
                "input_during_reset": Bin.values(1),
                "rewrite_recover": Bin.values(2),
                "miss_payload_ignored": Bin.values(3),
            },
            description="[CK-RESET] 写后异步复位全 miss、复位期间输入不消费、重写恢复与 miss 拍忽略残留 payload",
        ),
    ),
    description="FC-RESET 复位覆盖（CK-RESET，S-RESET）。",
)


FORMAL_DEFINITIONS = {
    "cold_start": COLD_START,
    "sector_hit": SECTOR_HIT,
    "identity_match": IDENTITY_MATCH,
    "page_match": PAGE_MATCH,
    "sfence_clear": SFENCE_CLEAR,
    "read_write_collision": READ_WRITE_COLLISION,
    "replace_visibility": REPLACE_VISIBILITY,
    "interface_timing": INTERFACE_TIMING,
    "reset_behavior": RESET_BEHAVIOR,
}

CK_GROUP_NAMES = {
    "CK-COLD": "cold_start",
    "CK-SECTOR": "sector_hit",
    "CK-ID": "identity_match",
    "CK-PAGE": "page_match",
    "CK-CLEAR": "sfence_clear",
    "CK-COLLISION": "read_write_collision",
    "CK-REPLACE": "replace_visibility",
    "CK-IFACE": "interface_timing",
    "CK-RESET": "reset_behavior",
}


class TlbStorageCoverage:
    """Per-execution formal coverage instances with explicit sampling entries."""

    def __init__(self):
        self.cold_start = COLD_START.instantiate("TlbStorageWrapper_3.cold_start")
        self.sector_hit = SECTOR_HIT.instantiate("TlbStorageWrapper_3.sector_hit")
        self.identity_match = IDENTITY_MATCH.instantiate("TlbStorageWrapper_3.identity_match")
        self.page_match = PAGE_MATCH.instantiate("TlbStorageWrapper_3.page_match")
        self.sfence_clear = SFENCE_CLEAR.instantiate("TlbStorageWrapper_3.sfence_clear")
        self.read_write_collision = READ_WRITE_COLLISION.instantiate(
            "TlbStorageWrapper_3.read_write_collision"
        )
        self.replace_visibility = REPLACE_VISIBILITY.instantiate(
            "TlbStorageWrapper_3.replace_visibility"
        )
        self.interface_timing = INTERFACE_TIMING.instantiate(
            "TlbStorageWrapper_3.interface_timing"
        )
        self.reset_behavior = RESET_BEHAVIOR.instantiate("TlbStorageWrapper_3.reset_behavior")

    @property
    def groups(self):
        return [
            self.cold_start,
            self.sector_hit,
            self.identity_match,
            self.page_match,
            self.sfence_clear,
            self.read_write_collision,
            self.replace_visibility,
            self.interface_timing,
            self.reset_behavior,
        ]

    def sample_cold(self, port, cold_case):
        return self.cold_start.sample(
            {"port": port, "cold_case": cold_case}, details=False
        )

    def sample_sector(self, port, subpage, result, concurrency):
        return self.sector_hit.sample(
            {
                "port": port,
                "subpage": subpage,
                "result": result,
                "concurrency": concurrency,
            },
            details=False,
        )

    def sample_identity(
        self, port, global_flag, id_axis, id_match, s2xlate_class, identity_case
    ):
        return self.identity_match.sample(
            {
                "port": port,
                "global_flag": global_flag,
                "id_axis": id_axis,
                "id_match": id_match,
                "s2xlate_class": s2xlate_class,
                "identity_case": identity_case,
            },
            details=False,
        )

    def sample_page(self, port, level, n_flag, level_boundary, edge_case):
        return self.page_match.sample(
            {
                "port": port,
                "level": level,
                "n_flag": n_flag,
                "level_boundary": level_boundary,
                "edge_case": edge_case,
            },
            details=False,
        )

    def sample_clear(self, port, clear_case):
        return self.sfence_clear.sample(
            {"port": port, "clear_case": clear_case}, details=False
        )

    def sample_collision(self, port, collision_case):
        return self.read_write_collision.sample(
            {"port": port, "collision_case": collision_case}, details=False
        )

    def sample_replace(self, port, replace_case, last_write_visible):
        return self.replace_visibility.sample(
            {
                "port": port,
                "replace_case": replace_case,
                "last_write_visible": last_write_visible,
            },
            details=False,
        )

    def sample_iface(self, port, iface_case):
        return self.interface_timing.sample(
            {"port": port, "iface_case": iface_case}, details=False
        )

    def sample_reset(self, port, reset_case):
        return self.reset_behavior.sample(
            {"port": port, "reset_case": reset_case}, details=False
        )


def create_coverage():
    return TlbStorageCoverage()
