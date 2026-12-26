"""Formal functional coverage model for TLBFA_2.

The model follows the behavior groups and checkpoints in
``ut_project/docs/spec/design/TLBFA_2.md`` and the scenarios in
``ut_project/docs/spec/verification/TLBFA_2.md``.

Each formal group corresponds to one checkpoint that has at least one
``planned`` behavior-matrix unit.  Checkpoints whose matrix units are all
``gap`` (CK-PERM, CK-WRITE, CK-CLEAR-SCOPE, CK-MULTIHIT-RECOVER) deliberately
have no formal group here: their independent expected values are not yet
available, so no formal hit may be fabricated for them.

Sampling is done from observed DUT snapshots (the actual request/response
fields and io_multiHit/io_access_* values) in the consumer path that also runs
the independent comparison.  The sampling entry for each group is the matching
``sample_*`` function below.  Groups use manual ``sample()`` calls so they must
not also be registered in an ``Execution`` coverage list.
"""

from toffee import Bin, CoverGroupDef, CoverPointDef, CrossDef, Iff

_GENERIC_EVENT = ("hit_response", "conflict_response")

COLD_DEF = CoverGroupDef(
    "TLBFA_2.FG-LOOKUP.FC-COLD.CK-COLD",
    (
        CoverPointDef(
            "query_shape",
            {
                "port0_only": Bin.values("port0_only"),
                "port1_only": Bin.values("port1_only"),
                "dual_port": Bin.values("dual_port"),
            },
            iff=Iff.equals("event", "query"),
            description="[CK-COLD] 空表查询参与的读口形态：单口 0/单口 1/双口并发",
        ),
        CoverPointDef(
            "hit_observed",
            {"miss": Bin.values(0)},
            iff=Iff.equals("event", "query"),
            description="[CK-COLD] 空表查询下一拍 io_r_resp_<p>_bits_hit 实测值（合同要求 miss）",
        ),
        CoverPointDef(
            "hit_violation",
            {"hit": Bin.values(1)},
            iff=Iff.equals("event", "query"),
            weight=0,
            description="[CK-COLD] 空表查询出现 hit=1 的诊断分布（规格禁止，不要求命中）",
        ),
        CoverPointDef(
            "multihit_observed",
            {"clear": Bin.values(0)},
            iff=Iff.equals("event", "query"),
            description="[CK-COLD] 空表查询下一拍全局 io_multiHit 实测值（合同要求 clear）",
        ),
        CoverPointDef(
            "multihit_violation",
            {"set": Bin.values(1)},
            iff=Iff.equals("event", "query"),
            weight=0,
            description="[CK-COLD] 空表查询出现 io_multiHit=1 的诊断分布（规格禁止，不要求命中）",
        ),
        CoverPointDef(
            "bubble_no_request",
            {"req_valid_low": Bin.values("req_valid_low")},
            iff=Iff.equals("event", "bubble"),
            description="[CK-COLD] 空泡拍 io_r_req_<p>_valid=0 不消费保留输出",
        ),
    ),
    description=(
        "FG-LOOKUP / FC-COLD / CK-COLD：复位释放后空表查询。观察 "
        "io_r_req_0/1_valid、下一拍 io_r_resp_0/1_bits_hit 与 io_multiHit；"
        "采样入口 sample_cold_query / sample_cold_bubble。"
    ),
)
COLD = COLD_DEF.instantiate("tlbfa2.FG-LOOKUP.FC-COLD.CK-COLD")

SECTOR_DEF = CoverGroupDef(
    "TLBFA_2.FG-LOOKUP.FC-SECTOR.CK-SECTOR",
    (
        CoverPointDef(
            "subpage",
            {f"sub{idx}": Bin.values(idx) for idx in range(8)},
            description="[CK-SECTOR] 被查询 VPN 的子页索引 0..7（8 子页轮转）",
        ),
        CoverPointDef(
            "hit_observed",
            {"miss": Bin.values(0), "hit": Bin.values(1)},
            description="[CK-SECTOR] 子页查询下一拍 io_r_resp_<p>_bits_hit 实测值",
        ),
        CoverPointDef(
            "read_port",
            {"port0": Bin.values(0), "port1": Bin.values(1)},
            description="[CK-SECTOR] 发起查询的读口编号 0/1",
        ),
        CoverPointDef(
            "concurrency",
            {
                "single": Bin.values("single"),
                "same_page_dual": Bin.values("same_page_dual"),
                "diff_page_dual": Bin.values("diff_page_dual"),
            },
            description="[CK-SECTOR] 同拍并发形态：单口/同页双口/异页双口",
        ),
        CoverPointDef(
            "subpage_outcome",
            {
                "sub0_miss": Bin.values("sub0_miss"),
                "sub1_miss": Bin.values("sub1_miss"),
                "sub2_hit": Bin.values("sub2_hit"),
                "sub3_miss": Bin.values("sub3_miss"),
                "sub4_miss": Bin.values("sub4_miss"),
                "sub5_miss": Bin.values("sub5_miss"),
                "sub6_miss": Bin.values("sub6_miss"),
                "sub7_miss": Bin.values("sub7_miss"),
            },
            description="[CK-SECTOR] 各子页合法实测结果：valididx 位 2 的子页 2 命中，其余 7 个子页失配",
        ),
        CoverPointDef(
            "ppn_expected",
            {"ppn_34565": Bin.values(0x34565)},
            iff=Iff.equals("hit_observed", 1),
            description="[CK-SECTOR] 命中实测 io_r_resp_<p>_bits_ppn_0=0x34565（由 0x34560>>3 与 ppn_low[2]=5 独立拼接）",
        ),
    ),
    (
        CrossDef("subpage_x_port", ("subpage", "read_port")),
        CrossDef("subpage_outcome_x_port", ("subpage_outcome", "read_port")),
        CrossDef("concurrency_x_hit", ("concurrency", "hit_observed")),
    ),
    description=(
        "FG-LOOKUP / FC-SECTOR / CK-SECTOR：4 KiB 叶项子页命中与 PPN 拼接。观察 "
        "io_r_req_<p>_bits_vpn、io_r_resp_<p>_bits_hit/ppn_0 与双口并发形态；"
        "采样入口 sample_sector。"
    ),
)
SECTOR = SECTOR_DEF.instantiate("tlbfa2.FG-LOOKUP.FC-SECTOR.CK-SECTOR")

ID_DEF = CoverGroupDef(
    "TLBFA_2.FG-LOOKUP.FC-ID.CK-ID",
    (
        CoverPointDef(
            "identifier",
            {"asid": Bin.values("asid"), "vmid": Bin.values("vmid")},
            description="[CK-ID] 本笔查询单改的标识字段：ASID 或 VMID",
        ),
        CoverPointDef(
            "global_flag",
            {"non_global": Bin.values(0), "global": Bin.values(1)},
            description="[CK-ID] 命中表项全局位 s1_entry_perm_g 实测语义类别",
        ),
        CoverPointDef(
            "mode",
            {"mode0": Bin.values(0), "non_zero": Bin.values(1, 2, 3)},
            description="[CK-ID] 查询 io_r_req_<p>_bits_s2xlate 模式 0/非零",
        ),
        CoverPointDef(
            "id_event",
            {
                "initial_match": Bin.values("initial_match"),
                "non_global_asid_miss": Bin.values("non_global_asid_miss"),
                "non_global_asid_restore_hit": Bin.values("non_global_asid_restore_hit"),
                "non_global_vmid_miss": Bin.values("non_global_vmid_miss"),
                "non_global_vmid_restore_hit": Bin.values("non_global_vmid_restore_hit"),
                "global_asid_exempt_hit": Bin.values("global_asid_exempt_hit"),
                "global_vmid_miss": Bin.values("global_vmid_miss"),
            },
            description="[CK-ID] 标识匹配事件：初始命中、单改失配、恢复命中、全局豁免与非零模式 VMID",
        ),
        CoverPointDef(
            "hit_observed",
            {"hit": Bin.values(1), "miss": Bin.values(0)},
            description="[CK-ID] 查询下一拍 io_r_resp_<p>_bits_hit 实测值",
        ),
    ),
    (
        CrossDef("global_x_identifier", ("global_flag", "identifier")),
        CrossDef("global_x_mode", ("global_flag", "mode")),
        CrossDef("identifier_x_hit", ("identifier", "hit_observed")),
    ),
    description=(
        "FG-LOOKUP / FC-ID / CK-ID：ASID/VMID/全局/模式标识匹配。观察 "
        "io_csr_satp_asid、io_csr_hgatp_vmid、写项 asid/vmid/perm_g 与 "
        "io_r_resp_<p>_bits_hit；采样入口 sample_id。"
    ),
)
ID = ID_DEF.instantiate("tlbfa2.FG-LOOKUP.FC-ID.CK-ID")

PAGE_DEF = CoverGroupDef(
    "TLBFA_2.FG-LOOKUP.FC-PAGE.CK-PAGE",
    (
        CoverPointDef(
            "level",
            {
                "level0_n1": Bin.values(0),
                "level1": Bin.values(1),
                "level2": Bin.values(2),
                "level3": Bin.values(3),
            },
            description="[CK-PAGE] 写入表项 s1_entry_level（level0 对应 N=1 项，其余对应 N=0 大页）",
        ),
        CoverPointDef(
            "n_flag",
            {"n0": Bin.values(0), "n1": Bin.values(1)},
            description="[CK-PAGE] 写入表项 s1_entry_n 实测类别",
        ),
        CoverPointDef(
            "vpn_region",
            {
                "inside_nonlast": Bin.values("inside_nonlast"),
                "inside_last": Bin.values("inside_last"),
                "outside_adjacent": Bin.values("outside_adjacent"),
            },
            description="[CK-PAGE] 查询 VPN 相对大页区域的位置：区域内非末页/末页/边界外相邻页",
        ),
        CoverPointDef(
            "hit_observed",
            {"hit": Bin.values(1), "miss": Bin.values(0)},
            description="[CK-PAGE] 查询下一拍 io_r_resp_<p>_bits_hit 实测值",
        ),
    ),
    (
        CrossDef("level_x_hit", ("level", "hit_observed")),
        CrossDef("level_x_region", ("level", "vpn_region")),
        CrossDef("n_x_hit", ("n_flag", "hit_observed")),
    ),
    description=(
        "FG-LOOKUP / FC-PAGE / CK-PAGE：level 1/2/3 大页与 N=1 零级项的 PPN 低位替换及"
        " VPN 边界。观察 io_r_req_<p>_bits_vpn、io_r_resp_<p>_bits_hit/ppn_0 与写项 "
        "level/n；采样入口 sample_page。"
    ),
)
PAGE = PAGE_DEF.instantiate("tlbfa2.FG-LOOKUP.FC-PAGE.CK-PAGE")

RESP_DEF = CoverGroupDef(
    "TLBFA_2.FG-LOOKUP.FC-RESP.CK-RESP",
    (
        CoverPointDef(
            "event",
            {
                "hit_response": Bin.values("hit_response"),
                "bubble": Bin.values("bubble"),
                "conflict_response": Bin.values("conflict_response"),
            },
            description="[CK-RESP] 响应事件类别：命中响应/空泡拍/多路冲突响应",
        ),
        CoverPointDef(
            "read_port",
            {"port0": Bin.values(0), "port1": Bin.values(1)},
            description="[CK-RESP] 观察的读口编号 0/1",
        ),
        CoverPointDef(
            "hit_observed",
            {"hit": Bin.values(1), "miss": Bin.values(0)},
            iff=Iff("event", _GENERIC_EVENT),
            description="[CK-RESP] 命中或冲突响应下一拍 io_r_resp_<p>_bits_hit 实测值",
        ),
        CoverPointDef(
            "data_observed",
            {"all_hit_fields_observed": Bin.values("all_hit_fields_observed")},
            iff=Iff.equals("event", "hit_response"),
            description="[CK-RESP] 命中响应拍逐项观察 ppn_0/pbmt_0/g_pbmt_0/perm_0_*/g_perm_0_*/s2xlate_0",
        ),
    ),
    (
        CrossDef("event_x_port", ("event", "read_port")),
        CrossDef(
            "hit_x_port",
            ("hit_observed", "read_port"),
            iff=Iff("event", _GENERIC_EVENT),
        ),
    ),
    description=(
        "FG-LOOKUP / FC-RESP / CK-RESP：响应时序、全字段与空泡/冲突响应。观察上一拍 "
        "io_r_req_<p>_valid、下一拍 io_r_resp_<p>_bits_* 与 io_multiHit；"
        "采样入口 sample_resp。"
    ),
)
RESP = RESP_DEF.instantiate("tlbfa2.FG-LOOKUP.FC-RESP.CK-RESP")

COLLISION_DEF = CoverGroupDef(
    "TLBFA_2.FG-WRITE.FC-COLLISION.CK-COLLISION",
    (
        CoverPointDef(
            "case",
            {
                "same_way_same_cycle": Bin.values("same_way_same_cycle"),
                "same_way_next_cycle": Bin.values("same_way_next_cycle"),
                "cross_way_same_cycle": Bin.values("cross_way_same_cycle"),
            },
            description="[CK-COLLISION] 读写碰撞场景：同路同拍/同路下一拍新读/异路同拍",
        ),
        CoverPointDef(
            "hit_observed",
            {"hit": Bin.values(1), "miss": Bin.values(0)},
            description="[CK-COLLISION] 对应读请求下一拍 io_r_resp_<p>_bits_hit 实测值",
        ),
        CoverPointDef(
            "case_outcome",
            {
                "same_way_cycle_excluded_miss": Bin.values("same_way_cycle_excluded_miss"),
                "next_cycle_new_hit": Bin.values("next_cycle_new_hit"),
                "cross_way_other_hit": Bin.values("cross_way_other_hit"),
            },
            description="[CK-COLLISION] 实测结果分类：同拍旧目标排除 miss/下次读新值 hit/异路 hit",
        ),
    ),
    description=(
        "FG-WRITE / FC-COLLISION / CK-COLLISION：同拍读写碰撞与无同沿旁路。观察 "
        "io_w_valid、io_w_bits_wayIdx、io_r_req_<p>_valid 与下一拍 "
        "io_r_resp_<p>_bits_hit；采样入口 sample_collision。"
    ),
)
COLLISION = COLLISION_DEF.instantiate("tlbfa2.FG-WRITE.FC-COLLISION.CK-COLLISION")

CLEAR_DEF = CoverGroupDef(
    "TLBFA_2.FG-FENCE.FC-CLEAR.CK-CLEAR",
    (
        CoverPointDef(
            "case_outcome",
            {
                "separate_after_miss": Bin.values("separate_after_miss"),
                "reset_rewrite_hit": Bin.values("reset_rewrite_hit"),
                "same_cycle_old_hit": Bin.values("same_cycle_old_hit"),
                "same_cycle_after_miss": Bin.values("same_cycle_after_miss"),
            },
            description="[CK-CLEAR] 普通全局 sfence 冲刷与恢复结果：错拍失配/复位重写命中/同拍旧读命中/同沿后失配",
        ),
        CoverPointDef(
            "fence_kind",
            {
                "global_sfence": Bin.values("global_sfence"),
                "reset_rewrite": Bin.values("reset_rewrite"),
            },
            description="[CK-CLEAR] 已确认的冲刷来源类别：普通全局 sfence（rs1=rs2=1,hv=hg=0）或复位重写",
        ),
        CoverPointDef(
            "read_port",
            {"port0": Bin.values(0), "port1": Bin.values(1)},
            description="[CK-CLEAR] 观察冲刷/恢复读响应的读口编号 0/1",
        ),
    ),
    description=(
        "FG-FENCE / FC-CLEAR / CK-CLEAR：普通全局 sfence 冲刷、同拍历史与复位恢复。观察 "
        "io_sfence_valid/bits_rs1/bits_rs2/bits_hv/bits_hg、reset 与 "
        "io_r_resp_<p>_bits_hit；采样入口 sample_clear。"
    ),
)
CLEAR = CLEAR_DEF.instantiate("tlbfa2.FG-FENCE.FC-CLEAR.CK-CLEAR")

WAY_DEF = CoverGroupDef(
    "TLBFA_2.FG-INTEGRITY.FC-WAY.CK-WAY",
    (
        CoverPointDef(
            "write_way_index",
            {
                "way0": Bin.values(0),
                "middle": Bin.range(1, 46),
                "way47": Bin.values(47),
            },
            iff=Iff.equals("event", "write"),
            description="[CK-WAY] 写口 io_w_bits_wayIdx 实测路号：首路 0/中间路 1..46/末路 47",
        ),
        CoverPointDef(
            "hit_observed",
            {"hit": Bin.values(1), "miss": Bin.values(0)},
            iff=Iff.equals("event", "read"),
            description="[CK-WAY] 写后查询下一拍 io_r_resp_<p>_bits_hit 实测值",
        ),
        CoverPointDef(
            "touch_port",
            {"port0": Bin.values(0), "port1": Bin.values(1)},
            iff=Iff.equals("event", "read"),
            description="[CK-WAY] 采样 io_access_<p>_touch_ways_* 的读口编号 0/1",
        ),
        CoverPointDef(
            "touch_ways_valid",
            {"valid": Bin.values(1), "invalid": Bin.values(0)},
            iff=Iff.equals("event", "read"),
            description="[CK-WAY] 单命中响应拍 io_access_<p>_touch_ways_valid 实测值",
        ),
        CoverPointDef(
            "touch_ways_bits",
            {
                "way0": Bin.values(0),
                "middle": Bin.range(1, 46),
                "way47": Bin.values(47),
            },
            iff=Iff.equals("event", "read"),
            description="[CK-WAY] 单命中响应拍 io_access_<p>_touch_ways_bits 实测路号",
        ),
    ),
    description=(
        "FG-INTEGRITY / FC-WAY / CK-WAY：路号 0/47（及中间路）写入、查询与触摸反馈。观察 "
        "io_w_bits_wayIdx、io_r_resp_<p>_bits_hit 与 io_access_<p>_touch_ways_valid/bits；"
        "采样入口 sample_way_write / sample_way_read。"
    ),
)
WAY = WAY_DEF.instantiate("tlbfa2.FG-INTEGRITY.FC-WAY.CK-WAY")

MULTIHIT_DEF = CoverGroupDef(
    "TLBFA_2.FG-INTEGRITY.FC-MULTIHIT-REJECT.CK-MULTIHIT",
    (
        CoverPointDef(
            "multi_hit_flag",
            {"asserted": Bin.values(1)},
            description="[CK-MULTIHIT] 重复标签冲突查询下一拍全局 io_multiHit 实测置位",
        ),
        CoverPointDef(
            "hit_observed",
            {"zero": Bin.values(0)},
            description="[CK-MULTIHIT] 冲突查询下一拍 io_r_resp_<p>_bits_hit 实测为 0",
        ),
        CoverPointDef(
            "translation_observed",
            {"neither_way": Bin.values("neither_way")},
            description="[CK-MULTIHIT] 冲突响应实测 ppn_0 不匹配两路任一路独立预期翻译",
        ),
        CoverPointDef(
            "read_port",
            {"port0": Bin.values(0), "port1": Bin.values(1)},
            description="[CK-MULTIHIT] 发起冲突查询的读口编号 0/1",
        ),
    ),
    description=(
        "FG-INTEGRITY / FC-MULTIHIT-REJECT / CK-MULTIHIT：重复标签双命中抑制。观察两有效路"
        " 写入后的 io_multiHit、io_r_resp_<p>_bits_hit 与 ppn_0；采样入口 sample_multihit。"
    ),
)
MULTIHIT = MULTIHIT_DEF.instantiate("tlbfa2.FG-INTEGRITY.FC-MULTIHIT-REJECT.CK-MULTIHIT")

FORMAL_GROUPS = {
    "CK-COLD": COLD,
    "CK-SECTOR": SECTOR,
    "CK-ID": ID,
    "CK-PAGE": PAGE,
    "CK-RESP": RESP,
    "CK-COLLISION": COLLISION,
    "CK-CLEAR": CLEAR,
    "CK-WAY": WAY,
    "CK-MULTIHIT": MULTIHIT,
}

SAMPLE_ENTRIES = {
    "CK-COLD": "sample_cold_query / sample_cold_bubble",
    "CK-SECTOR": "sample_sector",
    "CK-ID": "sample_id",
    "CK-PAGE": "sample_page",
    "CK-RESP": "sample_resp",
    "CK-COLLISION": "sample_collision",
    "CK-CLEAR": "sample_clear",
    "CK-WAY": "sample_way_write / sample_way_read",
    "CK-MULTIHIT": "sample_multihit",
}


def get_groups():
    """Return the formal coverage group instances for reporting and database export."""
    return list(FORMAL_GROUPS.values())


def sample_cold_query(query_shape, hit, multi_hit):
    COLD.sample(
        {
            "event": "query",
            "query_shape": query_shape,
            "hit_observed": int(hit),
            "hit_violation": int(hit),
            "multihit_observed": int(multi_hit),
            "multihit_violation": int(multi_hit),
            "bubble_no_request": "not_applicable",
        },
        details=False,
    )


def sample_cold_bubble():
    COLD.sample(
        {
            "event": "bubble",
            "query_shape": "none",
            "hit_observed": 0,
            "hit_violation": 0,
            "multihit_observed": 0,
            "multihit_violation": 0,
            "bubble_no_request": "req_valid_low",
        },
        details=False,
    )


def sample_sector(subpage, hit, read_port, concurrency, ppn):
    SECTOR.sample(
        {
            "subpage": int(subpage),
            "hit_observed": int(hit),
            "read_port": int(read_port),
            "concurrency": concurrency,
            "subpage_outcome": (
                f"sub{int(subpage)}_{'hit' if int(hit) == 1 else 'miss'}"
            ),
            "ppn_expected": int(ppn),
        },
        details=False,
    )


def sample_id(identifier, global_flag, mode, id_event, hit):
    ID.sample(
        {
            "identifier": identifier,
            "global_flag": int(global_flag),
            "mode": int(mode),
            "id_event": id_event,
            "hit_observed": int(hit),
        },
        details=False,
    )


def sample_page(level, n_flag, vpn_region, hit):
    PAGE.sample(
        {
            "level": int(level),
            "n_flag": int(n_flag),
            "vpn_region": vpn_region,
            "hit_observed": int(hit),
        },
        details=False,
    )


def sample_resp(event, read_port, hit=None, data_observed="not_applicable"):
    RESP.sample(
        {
            "event": event,
            "read_port": int(read_port),
            "hit_observed": int(hit) if hit is not None else 0,
            "data_observed": data_observed,
        },
        details=False,
    )


def sample_collision(case, hit, case_outcome):
    COLLISION.sample(
        {
            "case": case,
            "hit_observed": int(hit),
            "case_outcome": case_outcome,
        },
        details=False,
    )


def sample_clear(case_outcome, fence_kind, read_port):
    CLEAR.sample(
        {
            "case_outcome": case_outcome,
            "fence_kind": fence_kind,
            "read_port": int(read_port),
        },
        details=False,
    )


def sample_way_write(way_index):
    WAY.sample(
        {
            "event": "write",
            "write_way_index": int(way_index),
            "hit_observed": 0,
            "touch_port": 0,
            "touch_ways_valid": 0,
            "touch_ways_bits": 0,
        },
        details=False,
    )


def sample_way_read(touch_port, touch_valid, touch_bits, hit):
    WAY.sample(
        {
            "event": "read",
            "write_way_index": 0,
            "hit_observed": int(hit),
            "touch_port": int(touch_port),
            "touch_ways_valid": int(touch_valid),
            "touch_ways_bits": int(touch_bits),
        },
        details=False,
    )


def sample_multihit(multi_hit, hit, translation_observed, read_port):
    MULTIHIT.sample(
        {
            "multi_hit_flag": int(multi_hit),
            "hit_observed": int(hit),
            "translation_observed": translation_observed,
            "read_port": int(read_port),
        },
        details=False,
    )


def check_associations(design_checkpoints=None):
    """Return the checkpoint IDs that have a formal group and sampling entry."""
    present = {ck: name for ck, name in SAMPLE_ENTRIES.items() if ck in FORMAL_GROUPS}
    if design_checkpoints is not None:
        return {ck: present.get(ck) for ck in design_checkpoints}
    return present
