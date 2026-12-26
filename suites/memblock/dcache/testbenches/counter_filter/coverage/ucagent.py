from __future__ import annotations

from toffee import Bin, CoverGroupDef, CoverPointDef, CrossDef

MAX_INFLIGHT = 12


def idx_class(idx: int) -> str:
    if idx == 0:
        return "zero"
    if idx == 255:
        return "max"
    if idx < 128:
        return "low"
    return "high"


def occupancy_class(occupancy: int) -> str:
    if occupancy == 0:
        return "empty"
    if occupancy >= MAX_INFLIGHT:
        return "max_inflight"
    return "partial"


def enq_relation(identities: list[tuple[int, int]]) -> str:
    if len(identities) <= 1:
        return "none"
    if len(set(identities)) == 1:
        return "same_line"
    return "distinct"


QUERY_DEFINITION = CoverGroupDef(
    "cf.query",
    (
        CoverPointDef(
            "result",
            {
                "hit": Bin.values("hit"),
                "miss": Bin.values("miss"),
                "invalid": Bin.values("invalid"),
            },
            description="[CK-QUERY, CK-RESET] 实测查询命中、未命中与 req_valid=0 无效查询结果。",
        ),
        CoverPointDef(
            "query_port",
            {str(port): Bin.values(port) for port in range(3)},
            description="[CK-QUERY] 3 个查询端口并行独立比较。",
        ),
        CoverPointDef(
            "way",
            {str(way): Bin.values(way) for way in range(4)},
            description="[CK-QUERY] 4 个 way 的精确匹配结果。",
        ),
        CoverPointDef(
            "idx_class",
            {name: Bin.values(name) for name in ("zero", "low", "high", "max")},
            description="[CK-QUERY] idx 边界与中段区间查询。",
        ),
        CoverPointDef(
            "occupancy",
            {name: Bin.values(name) for name in ("empty", "partial", "max_inflight")},
            description="[CK-QUERY, CK-CAPACITY] 空、部分与合法满在途占用度下的查询。",
        ),
        CoverPointDef(
            "reset_mode",
            {
                "normal": Bin.values("normal"),
                "long_reset": Bin.values("long_reset"),
                "short_reset": Bin.values("short_reset"),
            },
            description="[CK-RESET, CK-RESET-PIPE] 长复位空态与短复位释放后的查询观察。",
        ),
        CoverPointDef(
            "timing",
            {
                "steady": Bin.values("steady"),
                "same_cycle_enq": Bin.values("same_cycle_enq"),
                "next_edge_after_enq": Bin.values("next_edge_after_enq"),
            },
            description="[CK-SAMECYCLE] 同拍入队查询不可见与下一沿可见性。",
        ),
    ),
    (
        CrossDef(
            "port_x_result",
            ("query_port", "result"),
            description="[CK-QUERY] 查询端口 × 命中/未命中/无效结果。",
        ),
        CrossDef(
            "result_x_way",
            ("result", "way"),
            description="[CK-QUERY] 查询结果 × 4 个 way。",
        ),
    ),
    description="CF-QUERY：查询结果、端口独立性、way/idx 范围、占用度、复位与同拍语义。",
)

ENQ_DEFINITION = CoverGroupDef(
    "cf.enq",
    (
        CoverPointDef(
            "ports_used",
            {str(count): Bin.values(count) for count in range(4)},
            description="[CK-ENQ] 同拍 0/1/2/3 个有效入队端口。",
        ),
        CoverPointDef(
            "relation",
            {
                "none": Bin.values("none"),
                "same_line": Bin.values("same_line"),
                "distinct": Bin.values("distinct"),
            },
            description="[CK-CAPACITY] 入队身份的重复与不同 line 组合。",
        ),
        CoverPointDef(
            "capacity",
            {"normal": Bin.values("normal"), "max_inflight": Bin.values("max_inflight")},
            description="[CK-CAPACITY] 普通入队与合法满在途 12 项边界。",
        ),
        CoverPointDef(
            "wrap",
            {"no_wrap": Bin.values("no_wrap"), "wrapped": Bin.values("wrapped")},
            description="[CK-CAPACITY] 15 槽环形指针回绕。",
        ),
        CoverPointDef(
            "occupancy_before",
            {name: Bin.values(name) for name in ("empty", "partial", "max_inflight")},
            description="[CK-CAPACITY] 入队前空、部分与满在途占用度。",
        ),
    ),
    (
        CrossDef(
            "occupancy_x_ports",
            ("occupancy_before", "ports_used"),
            description="[CK-ENQ, CK-CAPACITY] 入队前占用度 × 有效入队端口数。",
        ),
    ),
    description="CF-ENQ/CF-CAPACITY：端口组合、重复身份、容量边界与指针回绕。",
)

LIFETIME_DEFINITION = CoverGroupDef(
    "cf.lifetime",
    (
        CoverPointDef(
            "age",
            {
                "hit_age_0": Bin.values(0),
                "hit_age_1": Bin.values(1),
                "hit_age_2": Bin.values(2),
                "hit_age_3": Bin.values(3),
                "expired_miss": Bin.values(4),
                "not_applicable": Bin.ignore(Bin.values(-1)),
            },
            description="[CK-LIFETIME] 条目入队后 age 0..3 命中与 age 4 后过期 miss。",
        ),
    ),
    description="CF-LIFETIME：4 拍可见生命周期与过期清除。",
)

COVERAGE_DEFINITIONS = {
    "cf.query": QUERY_DEFINITION,
    "cf.enq": ENQ_DEFINITION,
    "cf.lifetime": LIFETIME_DEFINITION,
}


class CounterFilterCoverage:
    def __init__(self) -> None:
        self.query = QUERY_DEFINITION.instantiate("counter_filter.cf.query")
        self.enq = ENQ_DEFINITION.instantiate("counter_filter.cf.enq")
        self.lifetime = LIFETIME_DEFINITION.instantiate("counter_filter.cf.lifetime")

    def sample_query(
        self,
        *,
        port: int,
        result: str,
        idx: int,
        way: int,
        occupancy: int,
        reset_mode: str = "normal",
        timing: str = "steady",
        age: int | None = None,
        expired: bool = False,
    ) -> None:
        self.query.sample(
            {
                "result": result,
                "query_port": port,
                "way": way,
                "idx_class": idx_class(idx),
                "occupancy": occupancy_class(occupancy),
                "reset_mode": reset_mode,
                "timing": timing,
            },
            details=False,
        )
        if result == "hit":
            self.lifetime.sample({"age": age if age is not None else -1}, details=False)
        elif result == "miss" and expired:
            self.lifetime.sample({"age": 4}, details=False)

    def sample_enq(
        self,
        *,
        ports_used: int,
        relation: str,
        occupancy_before: int,
        occupancy_after: int,
        wrapped: bool,
    ) -> None:
        self.enq.sample(
            {
                "ports_used": ports_used,
                "relation": relation,
                "capacity": "max_inflight" if occupancy_after >= MAX_INFLIGHT else "normal",
                "wrap": "wrapped" if wrapped else "no_wrap",
                "occupancy_before": occupancy_class(occupancy_before),
            },
            details=False,
        )
