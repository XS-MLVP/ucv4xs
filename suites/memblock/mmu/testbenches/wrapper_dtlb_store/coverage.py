"""Functional coverage model for TlbStorageWrapper_2 (DUT key wrapper_dtlb_store).

Formal groups cover the seven confirmed checkpoints that own planned matrix
cells in docs/spec/verification/TlbStorageWrapper_2.md:

    CK-COLD      -> cold_query
    CK-SECTOR    -> sector_subpage
    CK-ID        -> id_scope
    CK-PAGE      -> page_boundary
    CK-CLEAR     -> clear_sfence
    CK-COLLISION -> write_collision
    CK-REPLACE   -> replace_visibility

Open checkpoints (CK-SFENCE-VARIANTS, CK-REPLACE-VICTIM, CK-MULTIHIT,
CK-PREFETCH, CK-S2X) only own gap units, so they are not formal coverage
targets.  Their still-unconfirmed observations are recorded in weight=0,
goal=0 diagnostic points and never contribute to formal goal accounting.

Sampling contract: every formal bin depends on request history, identity
matching, or expected-versus-observed classification that a raw signal bind
cannot express.  The monitor/checker consumption path that captures the next
cycle response snapshot must call the matching ``TlbStorageCoverage.sample_*``
entry point in the same path that compares the response with the independent
oracle.  ``TlbStorageCoverage`` instantiates one group per CK per run and its
sample methods validate every value against the declared bins so that the
coverage definition, CK tag, and sampling code stay consistent.
"""

from toffee import Bin, CoverGroupDef, CoverPointDef, CrossDef, Iff


COLD_GROUP = CoverGroupDef(
    "cold_query",
    (
        CoverPointDef(
            "request_pattern",
            {
                "r0_only": Bin.values("r0_only"),
                "r1_only": Bin.values("r1_only"),
                "both_ports": Bin.values("both_ports"),
            },
            iff=Iff.equals("read_accepted", 1),
            description="[CK-COLD] 复位后空表查询实际采入的读路组合：仅路0、仅路1、双路并发",
        ),
        CoverPointDef(
            "outcome",
            {"miss": Bin.values("miss")},
            source="observed_outcome",
            iff=Iff.equals("read_accepted", 1),
            description="[CK-COLD] 被采入的空表请求下一拍实际响应为 miss",
        ),
        CoverPointDef(
            "bubble_handling",
            {
                "bubble_after_hit": Bin.values("bubble_after_hit"),
                "read_after_bubble": Bin.values("read_after_bubble"),
            },
            source="bubble_kind",
            iff=Iff.equals("bubble_present", 1),
            description="[CK-COLD] 空拍不消费保留的旧 hit，空拍后新请求独立归属",
        ),
        CoverPointDef(
            "unexpected_hit",
            {"hit": Bin.values("hit")},
            source="observed_outcome",
            iff=Iff.equals("read_accepted", 1),
            weight=0,
            goal=0.0,
            description="[CK-COLD] 诊断：空表查询观察到非预期 hit（不计入正式目标）",
        ),
    ),
    (
        CrossDef(
            "pattern_x_outcome",
            ("request_pattern", "outcome"),
            description="[CK-COLD] 单路0/单路1/双路并发各自下一拍 miss 的组合",
        ),
    ),
    description="CK-COLD 空表冷启动查询与空拍归属覆盖（FC-COLD）",
)


SECTOR_GROUP = CoverGroupDef(
    "sector_subpage",
    (
        CoverPointDef(
            "read_port",
            {"r0": Bin.values("r0"), "r1": Bin.values("r1")},
            description="[CK-SECTOR] 实际消费响应的读路 0/1 轮转",
        ),
        CoverPointDef(
            "subpage_index",
            {str(i): Bin.values(i) for i in range(8)},
            description="[CK-SECTOR] 查询 VPN 低 3 位选中的 8 个子页索引",
        ),
        CoverPointDef(
            "match_kind",
            {
                "hit_valid_subpage": Bin.values("hit_valid_subpage"),
                "miss_invalid_subpage": Bin.values("miss_invalid_subpage"),
                "miss_tag_mismatch": Bin.values("miss_tag_mismatch"),
            },
            description="[CK-SECTOR] 有效子页命中、无效子页失配、异 tag 失配",
        ),
        CoverPointDef(
            "ppn_low",
            {str(i): Bin.values(i) for i in range(8)},
            iff=Iff.equals("is_hit", 1),
            description="[CK-SECTOR] 命中响应 PPN 低 3 位按 ppn_low 映射出现 0..7",
        ),
        CoverPointDef(
            "perm_vra",
            {"vra_all_set": Bin.values("vra_all_set")},
            source="perm_observation",
            iff=Iff.equals("is_hit", 1),
            description="[CK-SECTOR] 命中响应 perm v/r/a 按写入项返回",
        ),
        CoverPointDef(
            "concurrency",
            {
                "single_port": Bin.values("single_port"),
                "same_page_concurrent": Bin.values("same_page_concurrent"),
                "cross_page_concurrent": Bin.values("cross_page_concurrent"),
            },
            description="[CK-SECTOR] 单口、同页并发与异页并发查询",
        ),
    ),
    (
        CrossDef(
            "port_x_match",
            ("read_port", "match_kind"),
            include=(
                ("r0", "hit_valid_subpage"),
                ("r0", "miss_invalid_subpage"),
                ("r0", "miss_tag_mismatch"),
                ("r1", "hit_valid_subpage"),
                ("r1", "miss_invalid_subpage"),
                ("r1", "miss_tag_mismatch"),
            ),
            description="[CK-SECTOR] 读路0/1 各自覆盖命中、无效子页失配与异 tag 失配",
        ),
    ),
    description="CK-SECTOR 子页匹配与 PPN 组装覆盖（FC-SECTOR）",
)


ID_SCOPE_GROUP = CoverGroupDef(
    "id_scope",
    (
        CoverPointDef(
            "scope",
            {"global": Bin.values("global"), "nonglobal": Bin.values("nonglobal")},
            description="[CK-ID] 被查询项为全局或非全局",
        ),
        CoverPointDef(
            "identity_field",
            {"asid": Bin.values("asid"), "vmid": Bin.values("vmid")},
            description="[CK-ID] 单改/恢复的架构身份字段 ASID 或 VMID",
        ),
        CoverPointDef(
            "step",
            {
                "initial": Bin.values("initial"),
                "change": Bin.values("change"),
                "restore": Bin.values("restore"),
            },
            description="[CK-ID] 标识匹配、单字段改变与恢复步骤",
        ),
        CoverPointDef(
            "outcome",
            {"hit": Bin.values("hit"), "miss": Bin.values("miss")},
            source="observed_outcome",
            description="[CK-ID] 每次查询实际观察到的 hit/miss",
        ),
    ),
    (
        CrossDef(
            "scope_field_step_outcome",
            ("scope", "identity_field", "step", "outcome"),
            include=(
                ("nonglobal", "asid", "initial", "hit"),
                ("nonglobal", "asid", "change", "miss"),
                ("nonglobal", "asid", "restore", "hit"),
                ("nonglobal", "vmid", "initial", "hit"),
                ("nonglobal", "vmid", "change", "miss"),
                ("nonglobal", "vmid", "restore", "hit"),
                ("global", "asid", "initial", "hit"),
                ("global", "asid", "change", "hit"),
                ("global", "asid", "restore", "hit"),
                ("global", "vmid", "initial", "hit"),
                ("global", "vmid", "change", "miss"),
                ("global", "vmid", "restore", "hit"),
            ),
            description="[CK-ID] 全局/非全局 × ASID/VMID 的匹配、改变与恢复结果域",
        ),
    ),
    description="CK-ID ASID/VMID 标识匹配与全局豁免覆盖（FC-ID）",
)


PAGE_GROUP = CoverGroupDef(
    "page_boundary",
    (
        CoverPointDef(
            "page_level",
            {
                "L0": Bin.values("L0"),
                "L1": Bin.values("L1"),
                "L2": Bin.values("L2"),
                "L3": Bin.values("L3"),
            },
            description="[CK-PAGE] 大页层级 level0/1/2/3",
        ),
        CoverPointDef(
            "n_flag",
            {"n0": Bin.values("n0"), "n1": Bin.values("n1")},
            description="[CK-PAGE] entry_n=0 普通叶项与 entry_n=1 低4位替换",
        ),
        CoverPointDef(
            "region_position",
            {
                "first": Bin.values("first"),
                "middle": Bin.values("middle"),
                "last": Bin.values("last"),
                "adjacent_outside": Bin.values("adjacent_outside"),
            },
            description="[CK-PAGE] 对齐区域内首/中/末页与紧邻边界外查询",
        ),
        CoverPointDef(
            "outcome",
            {"hit": Bin.values("hit"), "miss": Bin.values("miss")},
            source="observed_outcome",
            description="[CK-PAGE] 边界内外查询实际观察到的 hit/miss",
        ),
    ),
    (
        CrossDef(
            "page_case",
            ("page_level", "n_flag", "region_position", "outcome"),
            include=(
                ("L0", "n0", "first", "hit"),
                ("L0", "n0", "middle", "hit"),
                ("L0", "n0", "last", "hit"),
                ("L0", "n0", "adjacent_outside", "miss"),
                ("L1", "n0", "first", "hit"),
                ("L1", "n0", "middle", "hit"),
                ("L1", "n0", "last", "hit"),
                ("L1", "n0", "adjacent_outside", "miss"),
                ("L2", "n0", "first", "hit"),
                ("L2", "n0", "middle", "hit"),
                ("L2", "n0", "last", "hit"),
                ("L2", "n0", "adjacent_outside", "miss"),
                ("L3", "n0", "first", "hit"),
                ("L3", "n0", "middle", "hit"),
                ("L3", "n0", "last", "hit"),
                ("L3", "n0", "adjacent_outside", "miss"),
                ("L0", "n1", "first", "hit"),
                ("L0", "n1", "middle", "hit"),
                ("L0", "n1", "last", "hit"),
                ("L0", "n1", "adjacent_outside", "miss"),
            ),
            description="[CK-PAGE] 四级大页与 N=1 的区域内外命中/失配结果域",
        ),
    ),
    description="CK-PAGE 大页层级、N=1 与边界覆盖（FC-PAGE）",
)


CLEAR_GROUP = CoverGroupDef(
    "clear_sfence",
    (
        CoverPointDef(
            "fence_kind",
            {"ordinary_global": Bin.values("ordinary_global")},
            iff=Iff.equals("fence_event", 1),
            description="[CK-CLEAR] 普通全局 sfence（rs1=rs2=1,hv=hg=0）事件",
        ),
        CoverPointDef(
            "clear_case",
            {
                "pre_fence": Bin.values("pre_fence"),
                "prior_read_before_fence": Bin.values("prior_read_before_fence"),
                "post_fence_read": Bin.values("post_fence_read"),
                "rewrite_no_reset": Bin.values("rewrite_no_reset"),
                "rewrite_after_reset": Bin.values("rewrite_after_reset"),
            },
            iff=Iff.equals("read_event", 1),
            description="[CK-CLEAR] 冲刷前命中、沿前旧读、沿后新读、非复位重写与复位重写恢复",
        ),
        CoverPointDef(
            "outcome",
            {"hit": Bin.values("hit"), "miss": Bin.values("miss")},
            source="observed_outcome",
            iff=Iff.equals("read_event", 1),
            description="[CK-CLEAR] 各冲刷/恢复场景读请求实际观察到的 hit/miss",
        ),
        CoverPointDef(
            "unconfirmed_same_cycle",
            {"same_cycle_read_fence": Bin.values("same_cycle_read_fence")},
            source="unconfirmed_case",
            iff=Iff.equals("unconfirmed_present", 1),
            weight=0,
            goal=0.0,
            description="[CK-CLEAR] 诊断：同拍读与普通全局 sfence 旧读归属（M-CLEAR-SAME-CYCLE gap，不计入正式目标）",
        ),
    ),
    (
        CrossDef(
            "case_x_outcome",
            ("clear_case", "outcome"),
            include=(
                ("pre_fence", "hit"),
                ("prior_read_before_fence", "hit"),
                ("post_fence_read", "miss"),
                ("rewrite_no_reset", "hit"),
                ("rewrite_after_reset", "hit"),
            ),
            description="[CK-CLEAR] 冲刷/恢复各步骤与其独立预期结果的组合",
        ),
    ),
    description="CK-CLEAR 普通全局 sfence 冲刷、时序与恢复覆盖（FC-CLEAR）",
)


COLLISION_GROUP = CoverGroupDef(
    "write_collision",
    (
        CoverPointDef(
            "collision_case",
            {
                "same_cycle_old": Bin.values("same_cycle_old"),
                "same_cycle_new": Bin.values("same_cycle_new"),
                "next_read_new": Bin.values("next_read_new"),
                "cross_port_hit": Bin.values("cross_port_hit"),
                "cross_port_miss": Bin.values("cross_port_miss"),
                "two_port_r0": Bin.values("two_port_r0"),
                "two_port_r1": Bin.values("two_port_r1"),
            },
            iff=Iff.equals("formal_event", 1),
            description="[CK-COLLISION] 同拍旧/新查询、下拍新读、跨路并发与两路轮转",
        ),
        CoverPointDef(
            "outcome",
            {"hit": Bin.values("hit"), "miss": Bin.values("miss")},
            source="observed_outcome",
            iff=Iff.equals("formal_event", 1),
            description="[CK-COLLISION] 同拍/下拍/并发查询实际观察到的 hit/miss",
        ),
        CoverPointDef(
            "unconfirmed_different_way",
            {"different_way_old": Bin.values("different_way_old")},
            source="unconfirmed_case",
            iff=Iff.equals("unconfirmed_present", 1),
            weight=0,
            goal=0.0,
            description="[CK-COLLISION] 诊断：异路同拍写前态旧键查询（M-COLL-DIFFWAY-OLD-HIT gap，不计入正式目标）",
        ),
    ),
    (
        CrossDef(
            "case_x_outcome",
            ("collision_case", "outcome"),
            include=(
                ("same_cycle_old", "miss"),
                ("same_cycle_new", "miss"),
                ("next_read_new", "hit"),
                ("cross_port_hit", "hit"),
                ("cross_port_miss", "miss"),
                ("two_port_r0", "hit"),
                ("two_port_r0", "miss"),
                ("two_port_r1", "hit"),
                ("two_port_r1", "miss"),
            ),
            description="[CK-COLLISION] 同拍排除/不旁路/下拍可见及跨路并发的预期结果组合",
        ),
    ),
    description="CK-COLLISION 同拍读写竞争与跨路归属覆盖（FC-COLLISION）",
)


REPLACE_GROUP = CoverGroupDef(
    "replace_visibility",
    (
        CoverPointDef(
            "write_pattern",
            {
                "interval": Bin.values("interval"),
                "consecutive": Bin.values("consecutive"),
                "full_table": Bin.values("full_table"),
            },
            iff=Iff.equals("write_event", 1),
            description="[CK-REPLACE] 间隔写、连续写与满表写激励实际发生",
        ),
        CoverPointDef(
            "requery_role",
            {
                "interval_key": Bin.values("interval_key"),
                "last_legal_write": Bin.values("last_legal_write"),
            },
            source="formal_requery_role",
            iff=Iff.equals("requery_event", 1),
            description="[CK-REPLACE] 间隔写键与连续写最后合法写的重查",
        ),
        CoverPointDef(
            "outcome",
            {"hit": Bin.values("hit")},
            source="observed_outcome",
            iff=Iff.equals("requery_event", 1),
            description="[CK-REPLACE] 间隔写与最后合法写重查实际观察到的 hit",
        ),
        CoverPointDef(
            "earlier_key_observation",
            {
                "earlier_key_hit": Bin.values("earlier_key_hit"),
                "earlier_key_miss": Bin.values("earlier_key_miss"),
            },
            iff=Iff.equals("earlier_present", 1),
            weight=0,
            goal=0.0,
            description="[CK-REPLACE] 诊断：连续写较早键 B 的存活组合（M-REPLACE-CONSEC-B-COMBO gap，不计入正式目标）",
        ),
    ),
    (
        CrossDef(
            "role_x_outcome",
            ("requery_role", "outcome"),
            include=(
                ("interval_key", "hit"),
                ("last_legal_write", "hit"),
            ),
            description="[CK-REPLACE] 间隔写键与最后合法写必须可查的组合",
        ),
    ),
    description="CK-REPLACE 替换与写可见性覆盖（FC-REPLACE）",
)


FORMAL_CHECKPOINT_GROUPS = {
    "CK-COLD": "cold_query",
    "CK-SECTOR": "sector_subpage",
    "CK-ID": "id_scope",
    "CK-PAGE": "page_boundary",
    "CK-CLEAR": "clear_sfence",
    "CK-COLLISION": "write_collision",
    "CK-REPLACE": "replace_visibility",
}

OPEN_CHECKPOINTS = (
    "CK-SFENCE-VARIANTS",
    "CK-REPLACE-VICTIM",
    "CK-MULTIHIT",
    "CK-PREFETCH",
    "CK-S2X",
)

_COLD_PATTERNS = ("r0_only", "r1_only", "both_ports")
_COLD_BUBBLES = ("bubble_after_hit", "read_after_bubble")
_SECTOR_PORTS = ("r0", "r1")
_SECTOR_REQUEST_CLASSES = ("valid_subpage", "invalid_subpage", "tag_mismatch")
_SECTOR_MATCH = {
    ("valid_subpage", 1): "hit_valid_subpage",
    ("invalid_subpage", 0): "miss_invalid_subpage",
    ("tag_mismatch", 0): "miss_tag_mismatch",
}
_SECTOR_CONCURRENCY = ("single_port", "same_page_concurrent", "cross_page_concurrent")
_CLEAR_CASES = (
    "pre_fence",
    "prior_read_before_fence",
    "post_fence_read",
    "rewrite_no_reset",
    "rewrite_after_reset",
)
_COLLISION_CASES = (
    "same_cycle_old",
    "same_cycle_new",
    "next_read_new",
    "cross_port_hit",
    "cross_port_miss",
    "two_port_r0",
    "two_port_r1",
)
_REPLACE_WRITES = ("interval", "consecutive", "full_table")
_REPLACE_ROLES = ("interval_key", "last_legal_write", "earlier_key")


def _one_of(field, value, allowed):
    if value not in allowed:
        raise ValueError(f"{field}={value!r} is not a declared bin; allowed={allowed}")


def _small_int(field, value):
    if not isinstance(value, int) or isinstance(value, bool) or not 0 <= value <= 7:
        raise ValueError(f"{field}={value!r} must be an integer in 0..7")


class TlbStorageCoverage:
    """Instantiate one group per confirmed checkpoint and sample observed DUT events."""

    def __init__(self):
        self.cold = COLD_GROUP.instantiate("TlbStorageWrapper_2.cold_query")
        self.sector = SECTOR_GROUP.instantiate("TlbStorageWrapper_2.sector_subpage")
        self.id_scope = ID_SCOPE_GROUP.instantiate("TlbStorageWrapper_2.id_scope")
        self.page = PAGE_GROUP.instantiate("TlbStorageWrapper_2.page_boundary")
        self.clear = CLEAR_GROUP.instantiate("TlbStorageWrapper_2.clear_sfence")
        self.collision = COLLISION_GROUP.instantiate("TlbStorageWrapper_2.write_collision")
        self.replace = REPLACE_GROUP.instantiate("TlbStorageWrapper_2.replace_visibility")
        self._by_name = {
            "cold_query": self.cold,
            "sector_subpage": self.sector,
            "id_scope": self.id_scope,
            "page_boundary": self.page,
            "clear_sfence": self.clear,
            "write_collision": self.collision,
            "replace_visibility": self.replace,
        }

    @property
    def groups(self):
        return tuple(self._by_name.values())

    def report(self):
        return {name: group.report() for name, group in self._by_name.items()}

    def sample_cold(self, *, read_accepted, request_pattern=None, observed_outcome=None,
                    bubble_kind=None):
        """[CK-COLD] Sample one monitor cycle for empty-table or bubble handling."""
        read_flag = int(bool(read_accepted))
        fields = {
            "read_accepted": read_flag,
            "request_pattern": "none",
            "observed_outcome": "none",
            "bubble_present": 0,
            "bubble_kind": "none",
        }
        if read_flag:
            _one_of("request_pattern", request_pattern, _COLD_PATTERNS)
            _one_of("observed_outcome", observed_outcome, ("miss", "hit"))
            fields["request_pattern"] = request_pattern
            fields["observed_outcome"] = observed_outcome
        if bubble_kind is not None:
            _one_of("bubble_kind", bubble_kind, _COLD_BUBBLES)
            fields["bubble_present"] = 1
            fields["bubble_kind"] = bubble_kind
        return self.cold.sample(fields)

    def sample_sector(self, *, read_port, subpage_index, request_class, hit,
                      concurrency, ppn_low=None, perm_vra="vra_all_set"):
        """[CK-SECTOR] Sample one consumed per-port response from the monitor snapshot."""
        _one_of("read_port", read_port, _SECTOR_PORTS)
        _small_int("subpage_index", subpage_index)
        _one_of("request_class", request_class, _SECTOR_REQUEST_CLASSES)
        _one_of("concurrency", concurrency, _SECTOR_CONCURRENCY)
        hit_flag = int(bool(hit))
        match_kind = _SECTOR_MATCH.get((request_class, hit_flag), "unexpected")
        fields = {
            "read_port": read_port,
            "subpage_index": subpage_index,
            "match_kind": match_kind,
            "is_hit": hit_flag,
            "ppn_low": "none",
            "perm_observation": "none",
            "concurrency": concurrency,
        }
        if hit_flag:
            _small_int("ppn_low", ppn_low)
            _one_of("perm_vra", perm_vra, ("vra_all_set", "other"))
            fields["ppn_low"] = ppn_low
            fields["perm_observation"] = perm_vra
        return self.sector.sample(fields)

    def sample_id_scope(self, *, scope, identity_field, step, hit):
        """[CK-ID] Sample one query in an ASID/VMID match, change, or restore step."""
        _one_of("scope", scope, ("global", "nonglobal"))
        _one_of("identity_field", identity_field, ("asid", "vmid"))
        _one_of("step", step, ("initial", "change", "restore"))
        return self.id_scope.sample({
            "scope": scope,
            "identity_field": identity_field,
            "step": step,
            "observed_outcome": "hit" if hit else "miss",
        })

    def sample_page(self, *, level, n_flag, position, hit):
        """[CK-PAGE] Sample one aligned large-page or N=1 boundary query."""
        _one_of("level", level, ("L0", "L1", "L2", "L3"))
        _one_of("n_flag", n_flag, ("n0", "n1"))
        _one_of("position", position, ("first", "middle", "last", "adjacent_outside"))
        return self.page.sample({
            "page_level": level,
            "n_flag": n_flag,
            "region_position": position,
            "observed_outcome": "hit" if hit else "miss",
        })

    def sample_clear(self, *, event, clear_case=None, hit=None,
                     fence_kind="ordinary_global", unconfirmed_case=None):
        """[CK-CLEAR] Sample one ordinary global sfence or a read around it."""
        fields = {
            "fence_event": 0,
            "read_event": 0,
            "fence_kind": "none",
            "clear_case": "none",
            "observed_outcome": "none",
            "unconfirmed_present": 0,
            "unconfirmed_case": "none",
        }
        if event == "fence":
            _one_of("fence_kind", fence_kind, ("ordinary_global",))
            fields["fence_event"] = 1
            fields["fence_kind"] = fence_kind
        elif event == "read":
            _one_of("clear_case", clear_case, _CLEAR_CASES)
            if hit is None:
                raise ValueError("hit is required for a clear read event")
            fields["read_event"] = 1
            fields["clear_case"] = clear_case
            fields["observed_outcome"] = "hit" if hit else "miss"
        else:
            raise ValueError(f"event={event!r} must be 'fence' or 'read'")
        if unconfirmed_case is not None:
            _one_of("unconfirmed_case", unconfirmed_case, ("same_cycle_read_fence",))
            fields["unconfirmed_present"] = 1
            fields["unconfirmed_case"] = unconfirmed_case
        return self.clear.sample(fields)

    def sample_collision(self, *, collision_case=None, hit=None, unconfirmed_case=None):
        """[CK-COLLISION] Sample one same-cycle, next-read, or cross-port query."""
        fields = {
            "formal_event": 0,
            "collision_case": "none",
            "observed_outcome": "none",
            "unconfirmed_present": 0,
            "unconfirmed_case": "none",
        }
        if collision_case is not None:
            _one_of("collision_case", collision_case, _COLLISION_CASES)
            if hit is None:
                raise ValueError("hit is required for a formal collision case")
            fields["formal_event"] = 1
            fields["collision_case"] = collision_case
            fields["observed_outcome"] = "hit" if hit else "miss"
        if unconfirmed_case is not None:
            _one_of("unconfirmed_case", unconfirmed_case, ("different_way_old",))
            fields["unconfirmed_present"] = 1
            fields["unconfirmed_case"] = unconfirmed_case
        if not fields["formal_event"] and not fields["unconfirmed_present"]:
            raise ValueError("collision sample needs collision_case or unconfirmed_case")
        return self.collision.sample(fields)

    def sample_replace_write(self, write_pattern):
        """[CK-REPLACE] Sample one observed write sequence pattern."""
        _one_of("write_pattern", write_pattern, _REPLACE_WRITES)
        return self.replace.sample({
            "write_event": 1,
            "write_pattern": write_pattern,
            "requery_event": 0,
            "formal_requery_role": "none",
            "observed_outcome": "none",
            "earlier_present": 0,
            "earlier_key_observation": "none",
        })

    def sample_replace_read(self, *, requery_role, hit):
        """[CK-REPLACE] Sample one requery of an interval key, last write, or earlier key."""
        _one_of("requery_role", requery_role, _REPLACE_ROLES)
        if requery_role == "earlier_key":
            return self.replace.sample({
                "write_event": 0,
                "write_pattern": "none",
                "requery_event": 0,
                "formal_requery_role": "none",
                "observed_outcome": "none",
                "earlier_present": 1,
                "earlier_key_observation": (
                    "earlier_key_hit" if hit else "earlier_key_miss"
                ),
            })
        return self.replace.sample({
            "write_event": 0,
            "write_pattern": "none",
            "requery_event": 1,
            "formal_requery_role": requery_role,
            "observed_outcome": "hit" if hit else "miss",
            "earlier_present": 0,
            "earlier_key_observation": "none",
        })


def create_coverage():
    """Create one run-scoped TlbStorageCoverage collection."""
    return TlbStorageCoverage()


def check_spec_consistency(design_path, verification_path):
    """Cross-check spec matrix and coverage model linkage without running the DUT."""
    import re
    from pathlib import Path
    import yaml

    def load_block(path, kind):
        text = Path(path).read_text(encoding="utf-8")
        for match in re.finditer(r"```ya?ml\s*\n(.*?)\n```", text, re.S):
            data = yaml.safe_load(match.group(1))
            if isinstance(data, dict) and data.get("kind") == kind:
                return data
        raise ValueError(f"no kind={kind} YAML block in {path}")

    design = load_block(design_path, "design")
    verification = load_block(verification_path, "verification")
    errors = []

    requirements = {r["id"] for r in design["requirements"]}
    checkpoint_req = {c["id"]: c["requirement"] for c in design["checkpoints"]}
    scenarios = {s["id"]: s for s in verification["scenarios"]}

    active_checkpoints = set()
    planned_checkpoints = set()
    for cell in verification["behavior_matrix"]:
        sid = cell["scenario"]
        cid = cell["checkpoint"]
        if sid not in scenarios:
            errors.append(f"matrix {cell['id']}: unknown scenario {sid}")
            continue
        scenario = scenarios[sid]
        if scenario["requirement"] not in requirements:
            errors.append(
                f"scenario {sid}: unknown requirement {scenario['requirement']}"
            )
        if cid not in checkpoint_req:
            errors.append(f"matrix {cell['id']}: unknown checkpoint {cid}")
        elif checkpoint_req[cid] != scenario["requirement"]:
            errors.append(
                f"matrix {cell['id']}: checkpoint {cid} belongs to "
                f"{checkpoint_req[cid]}, scenario {sid} belongs to "
                f"{scenario['requirement']}"
            )
        status = cell.get("status")
        if status in ("gap", "na", "out-of-domain") and not cell.get("reason"):
            errors.append(f"matrix {cell['id']}: status {status} needs a reason")
        if scenario.get("status") == "active":
            active_checkpoints.add(cid)
        if status == "planned":
            planned_checkpoints.add(cid)

    for cid in sorted(planned_checkpoints):
        if cid not in FORMAL_CHECKPOINT_GROUPS:
            errors.append(
                f"checkpoint {cid} has planned cells but no formal coverage group"
            )
    for cid in sorted(active_checkpoints):
        if cid not in FORMAL_CHECKPOINT_GROUPS:
            errors.append(f"active checkpoint {cid} has no formal coverage group")

    source = Path(__file__).read_text(encoding="utf-8")
    for ck, group_name in FORMAL_CHECKPOINT_GROUPS.items():
        if f"[{ck}]" not in source:
            errors.append(f"coverage model has no point/cross tagged [{ck}]")
        if f'"{group_name}"' not in source:
            errors.append(f"coverage group {group_name} is not declared")
    for cid in OPEN_CHECKPOINTS:
        if cid in FORMAL_CHECKPOINT_GROUPS:
            errors.append(f"open checkpoint {cid} must not be a formal coverage target")

    if errors:
        raise AssertionError(
            "spec/coverage consistency errors:\n" + "\n".join(errors)
        )
    return {
        "planned_checkpoints": sorted(planned_checkpoints),
        "active_checkpoints": sorted(active_checkpoints),
        "formal_groups": dict(FORMAL_CHECKPOINT_GROUPS),
    }
