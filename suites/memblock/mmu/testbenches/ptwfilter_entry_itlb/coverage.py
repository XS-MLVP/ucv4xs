"""Functional coverage model for PTWFilterEntry.

Every group maps to a requirement/coverage target in
``docs/spec/design/PTWFilterEntry.md`` and every formal point or cross starts
its description with the confirmed checkpoint ID it traces to.  Sampling is
performed by the environment/monitor at the phase stated in each description:
rising-edge pre-clock snapshots for combinational outputs/inputs, or the
post-edge probe cycle for release/reuse consequences.  No count in this module
claims that a run already hit a bin.
"""

from toffee import Bin, CoverGroupDef, CoverPointDef, CrossDef, Iff


ENTRY = CoverGroupDef(
    "COV-ENTRY",
    (
        CoverPointDef(
            "lookup_valid",
            {"low": Bin.values(0), "high": Bin.values(1)},
            source="lookup_valid",
            description=(
                "[CK-INPUT] 每个上升沿沿前采样 io_tlb_req_0_valid（0/1）的有效/空闲组合；"
                "有效 lookup 的 VPN/模式/getGpa 已知性由 CK-INPUT 前提检查约束"
            ),
        ),
        CoverPointDef(
            "reply_valid",
            {"low": Bin.values(0), "high": Bin.values(1)},
            source="reply_valid",
            description=(
                "[CK-INPUT] 每个上升沿沿前采样 io_ptw_resp_valid（0/1）；"
                "有效响应字段与实时 context 已知性由 CK-INPUT 前提检查约束"
            ),
        ),
        CoverPointDef(
            "walk_ready",
            {"low": Bin.values(0), "high": Bin.values(1)},
            source="walk_ready",
            description="[CK-INPUT] 每个上升沿沿前采样 io_ptw_req_0_ready（0/1）的合法背压/就绪电平",
        ),
        CoverPointDef(
            "flush",
            {"low": Bin.values(0), "high": Bin.values(1)},
            source="flush",
            description="[CK-INPUT] 每个上升沿沿前采样 io_flush（0/1）的合法同步控制电平",
        ),
        CoverPointDef(
            "lookup_outcome",
            {
                "invalid": Bin.values("invalid"),
                "allocated": Bin.values("allocated"),
                "duplicate": Bin.values("duplicate"),
                "full_rejected": Bin.values("full_rejected"),
                "cover_suppressed": Bin.values("cover_suppressed"),
                "flush_suppressed": Bin.values("flush_suppressed"),
            },
            source="lookup_outcome",
            description=(
                "[CK-ALLOC] 写入沿沿前按独立参考表分类本拍 lookup 结果（无效/新键接纳/重复/满表拒绝/"
                "同拍有效 reply 覆盖抑制/冲刷抑制），并由后续 walk 握手或 notice 探测核对"
            ),
        ),
        CoverPointDef(
            "lookup_key_relation",
            {
                "none": Bin.values("none"),
                "new_key": Bin.values("new_key"),
                "same_vpn_mode": Bin.values("same_vpn_mode"),
                "same_vpn_diff_mode": Bin.values("same_vpn_diff_mode"),
                "diff_vpn_same_mode": Bin.values("diff_vpn_same_mode"),
            },
            source="lookup_key_relation",
            description=(
                "[CK-ALLOC] 有效 lookup 键与表内有效旧项的 38 位 VPN + 2 位 s2xlate 关系："
                "新键、同 VPN+模式（重复）、仅模式不同、仅 VPN 不同；getGpa/上下文/sent 不参与键"
            ),
        ),
        CoverPointDef(
            "alloc_slot",
            {str(slot): Bin.values(slot) for slot in range(8)},
            source="alloc_slot",
            iff=Iff.equals("lookup_outcome", "allocated"),
            description=(
                "[CK-ALLOC] 被接纳新键写入的最低空位编号 0..7；观察后续 walk 握手载荷与独立槽位预测"
            ),
        ),
        CoverPointDef(
            "alloc_occupancy",
            {str(n): Bin.values(n) for n in range(9)},
            source="alloc_occupancy",
            iff=Iff.equals("lookup_valid", 1),
            description="[CK-ALLOC] 有效 lookup 写入沿前已占用槽位数 0..8（8 为满表）",
        ),
        CoverPointDef(
            "lookup_getgpa",
            {"clear": Bin.values(0), "set": Bin.values(1)},
            source="lookup_getgpa",
            iff=Iff.equals("lookup_valid", 1),
            description="[CK-ALLOC] 有效 lookup 载荷 getGpa 位 0/1（含重复提交翻转 getGpa 的样本）",
        ),
        CoverPointDef(
            "alloc_getgpa",
            {"clear": Bin.values(0), "set": Bin.values(1)},
            source="alloc_getgpa",
            iff=Iff.equals("lookup_outcome", "allocated"),
            description="[CK-ALLOC] 被接纳新键保存的首次 getGpa 标志 0/1；重复提交后应保持首次值",
        ),
        CoverPointDef(
            "same_cycle_compete",
            {
                "none": Bin.values("none"),
                "reply_hits_old": Bin.values("reply_hits_old"),
                "reply_covers_candidate": Bin.values("reply_covers_candidate"),
                "reply_hits_old_and_covers": Bin.values("reply_hits_old_and_covers"),
                "flush_active": Bin.values("flush_active"),
            },
            source="same_cycle_compete",
            iff=Iff.equals("lookup_valid", 1),
            description=(
                "[CK-ALLOC] 有效 lookup 同拍竞争分类：无竞争、有效 reply 命中旧项、有效 reply 覆盖候选、"
                "既命中旧项又覆盖候选、io_flush 同拍；由独立匹配模型分类并与沿后观察核对"
            ),
        ),
    ),
    (
        CrossDef(
            "input_control_cross",
            ("lookup_valid", "reply_valid", "walk_ready", "flush"),
            description=(
                "[CK-INPUT] 上升沿沿前 lookup_valid×reply_valid×io_ptw_req_0_ready×io_flush 的"
                " 16 种合法控制组合"
            ),
        ),
    ),
    goal=100.0,
    description=(
        "FC-ENTRY / CK-INPUT & CK-ALLOC：观察入口控制组合与 lookup 过滤分配结果；"
        "采样源为每个上升沿沿前的真实输入/控制快照和独立参考表分类，后续经 walk 握手与 notice 探测核对"
    ),
)


SEND = CoverGroupDef(
    "COV-SEND",
    (
        CoverPointDef(
            "walk_valid",
            {"low": Bin.values(0), "high": Bin.values(1)},
            source="walk_valid",
            description="[CK-SEND] 每个上升沿沿前组合输出 io_ptw_req_0_valid（0/1）与独立待发集合非空等价",
        ),
        CoverPointDef(
            "walk_ready",
            {"low": Bin.values(0), "high": Bin.values(1)},
            source="walk_ready",
            description="[CK-SEND] 每个上升沿沿前采样 io_ptw_req_0_ready（0/1）",
        ),
        CoverPointDef(
            "handshake",
            {"no": Bin.values(0), "yes": Bin.values(1)},
            source="handshake",
            description="[CK-SEND] 上升沿 io_ptw_req_0_valid && io_ptw_req_0_ready 成交标志（每拍至多一笔）",
        ),
        CoverPointDef(
            "selected_slot",
            {str(slot): Bin.values(slot) for slot in range(8)},
            source="selected_slot",
            iff=Iff.equals("handshake", 1),
            description="[CK-SEND] 握手沿选中并成交的待发槽编号 0..7（覆盖首/中/末槽）",
        ),
        CoverPointDef(
            "selected_mode",
            {str(mode): Bin.values(mode) for mode in range(4)},
            source="selected_mode",
            iff=Iff.equals("handshake", 1),
            description="[CK-SEND] 握手沿载荷 io_ptw_req_0_bits_s2xlate 模式 0..3",
        ),
        CoverPointDef(
            "pending_count",
            {str(n): Bin.values(n) for n in range(9)},
            source="pending_count",
            description="[CK-SEND] 沿前有效且未发（待发）项数量 0..8，用于核对 walk valid 与候选数",
        ),
        CoverPointDef(
            "compete_event",
            {
                "none": Bin.values("none"),
                "reply_hit": Bin.values("reply_hit"),
                "flush": Bin.values("flush"),
                "reply_hit_and_flush": Bin.values("reply_hit_and_flush"),
            },
            source="compete_event",
            iff=Iff.equals("walk_valid", 1),
            description=(
                "[CK-SEND] walk 有效当拍与命中释放/冲刷的同拍竞争分类：无、有效 reply 命中、"
                "io_flush、两者同拍；沿前组合输出与握手记录、沿后状态分别核对"
            ),
        ),
    ),
    (
        CrossDef(
            "handshake_cross",
            ("walk_valid", "walk_ready"),
            description=(
                "[CK-SEND] io_ptw_req_0_valid×io_ptw_req_0_ready 的 4 种握手/空选/背压组合"
            ),
        ),
    ),
    goal=100.0,
    description=(
        "FC-SEND / CK-SEND：观察 walk 有效、ready 背压、握手成交及同拍释放/冲刷竞争；"
        "采样源为每个上升沿沿前 io_ptw_req_0_valid/ready/vpn/s2xlate 真实快照与独立待发集合预测"
    ),
)


WAIT = CoverGroupDef(
    "COV-WAIT",
    (
        CoverPointDef(
            "wait_event",
            {
                "empty": Bin.values("empty"),
                "hold": Bin.values("hold"),
                "reselect_lower": Bin.values("reselect_lower"),
                "release_after_wait": Bin.values("release_after_wait"),
            },
            source="wait_event",
            description=(
                "[CK-WAIT] 等待轨迹分类：empty（无待发项）、hold（ready=0 候选不变连续保持）、"
                "reselect_lower（背压中写入更低编号空位后下一拍改选）、release_after_wait（多拍背压后 ready=1 成交）"
            ),
        ),
        CoverPointDef(
            "ready_low_streak",
            {
                "0": Bin.values("0"),
                "1": Bin.values("1"),
                "2_plus": Bin.values("2_plus"),
            },
            source="ready_low_streak",
            description="[CK-WAIT] io_ptw_req_0_ready=0 连续上升沿拍数分类（0/1/2 拍及以上）",
        ),
    ),
    goal=100.0,
    description=(
        "FC-SEND / CK-WAIT：观察空选、背压保持与背压中低号空位写入改选三类等待轨迹；"
        "采样源为逐拍 io_ptw_req_0_valid/ready/vpn/s2xlate 与沿前待发集合重算结果"
    ),
)


HIT = CoverGroupDef(
    "COV-HIT",
    (
        CoverPointDef(
            "resp_valid",
            {"low": Bin.values(0), "high": Bin.values(1)},
            source="resp_valid",
            description=(
                "[CK-HIT] 每个上升沿沿前采样 io_ptw_resp_valid（0/1）；无效响应核对两通知位均低且不释放不抑制分配"
            ),
        ),
        CoverPointDef(
            "resp_mode",
            {str(mode): Bin.values(mode) for mode in range(4)},
            source="resp_mode",
            iff=Iff.equals("resp_valid", 1),
            description="[CK-HIT] 有效 reply 的 io_ptw_resp_bits_s2xlate 模式 0..3",
        ),
        CoverPointDef(
            "resp_level",
            {str(level): Bin.values(level) for level in range(4)},
            source="resp_level",
            iff=Iff.equals("resp_valid", 1),
            description=(
                "[CK-HIT] 有效 reply 的有效层级 L0..L3（模式 0/1/3 取 s1_entry_level，模式 2 取 s2_entry_level）"
            ),
        ),
        CoverPointDef(
            "resp_n",
            {"off": Bin.values(0), "on": Bin.values(1)},
            source="resp_n",
            iff=Iff.equals("resp_valid", 1),
            description=(
                "[CK-HIT] 有效 reply 的范围位 N 0/1（模式 0/1/2 取对应 entry_n，模式 3 取合并后的 N）"
            ),
        ),
        CoverPointDef(
            "resp_global",
            {"off": Bin.values(0), "on": Bin.values(1)},
            source="resp_global",
            iff=Iff.equals("resp_valid", 1),
            description="[CK-HIT] 有效 reply 的全局位 perm_g 0/1（核对全局位与 VMID 条件交叉）",
        ),
        CoverPointDef(
            "hit_count",
            {"zero": Bin.values("zero"), "single": Bin.values("single"), "multi": Bin.values("multi")},
            source="hit_count",
            iff=Iff.equals("resp_valid", 1),
            description="[CK-HIT] 有效 reply 当拍命中旧项数量分类：零命中/单命中/多命中（≥2）",
        ),
        CoverPointDef(
            "hit_notice",
            {
                "zero_hit": Bin.values("zero_hit"),
                "hit_getgpa0": Bin.values("hit_getgpa0"),
                "hit_getgpa1": Bin.values("hit_getgpa1"),
            },
            source="hit_notice",
            iff=Iff.equals("resp_valid", 1),
            description=(
                "[CK-HIT] 有效 reply 当拍组合通知分类：零命中（io_refill=0）、命中且最低编号旧项 getGpa=0、"
                "命中且最低编号旧项 getGpa=1"
            ),
        ),
        CoverPointDef(
            "context_match",
            {
                "ctx_match": Bin.values("ctx_match"),
                "ctx_mismatch": Bin.values("ctx_mismatch"),
                "global_match": Bin.values("global_match"),
            },
            source="context_match",
            iff=Iff.equals("resp_valid", 1),
            description=(
                "[CK-HIT] 有效 reply 的上下文条件分类（按模式取实时 CSR）：上下文全匹配、"
                "ASID/VMID 不匹配、全局位为 1；独立模型当拍取实时 CSR 预测"
            ),
        ),
        CoverPointDef(
            "vmid_boundary",
            {
                "not_applicable": Bin.values("not_applicable"),
                "high_two_diff": Bin.values("high_two_diff"),
                "low14_equal_high_zero": Bin.values("low14_equal_high_zero"),
                "low14_diff": Bin.values("low14_diff"),
            },
            source="vmid_boundary",
            iff=Iff.equals("resp_valid", 1),
            description=(
                "[CK-HIT] VMID 比较边界分类：模式 0 不适用、HGATP VMID 高两位非零且低 14 位等于响应"
                "（全宽比较不命中）、高两位为零且低 14 位相等、低 14 位不同"
            ),
        ),
        CoverPointDef(
            "l0_index",
            {
                "mode0_l0_n0_index_hit": Bin.values("mode0_l0_n0_index_hit"),
                "mode0_l0_n0_index_miss": Bin.values("mode0_l0_n0_index_miss"),
                "other_ignored": Bin.values("other_ignored"),
            },
            source="l0_index",
            iff=Iff.equals("resp_valid", 1),
            description=(
                "[CK-HIT] 索引位图条件分类：L0 N0 模式 0 的 valididx[vpn[2:0]] 命中/不命中、"
                "其余层级或范围情形忽略索引位图；vpn 取最小编号且通过 [37:3] 比较的"
                "有效旧项（无旧项时取同拍候选），与 RTL 按旧项 vpn[2:0] 选位一致"
            ),
        ),
        CoverPointDef(
            "mode3_merge_case",
            {
                "not_mode3": Bin.values("not_mode3"),
                "n0_lt": Bin.values("n0_lt"),
                "n0_gt": Bin.values("n0_gt"),
                "n0_eq": Bin.values("n0_eq"),
                "n1_lt": Bin.values("n1_lt"),
                "n1_gt": Bin.values("n1_gt"),
                "n1_eq": Bin.values("n1_eq"),
            },
            source="mode3_merge_case",
            iff=Iff.equals("resp_valid", 1),
            description=(
                "[CK-HIT] 模式 3 合并结果分类：L=min(L1,L2) 的小于/大于/等于关系 × 合并 N=0/1；"
                "非模式 3 记 not_mode3"
            ),
        ),
        CoverPointDef(
            "release_probe",
            {
                "none": Bin.values("none"),
                "hit_released": Bin.values("hit_released"),
                "miss_retained": Bin.values("miss_retained"),
            },
            source="release_probe",
            description=(
                "[CK-HIT] 释放沿之后再探测分类：常规响应拍记 none、命中旧项再探测确认已释放、"
                "未命中旧项再探测确认保留且可继续发射或命中"
            ),
        ),
        CoverPointDef(
            "invalid_notice_bits",
            {"both_low": Bin.values(0)},
            source="invalid_notice_bits",
            iff=Iff.equals("resp_valid", 0),
            description=(
                "[CK-HIT] io_ptw_resp_valid=0 当拍 [(io_refill<<1)|io_getGpa] 必须为 0（两通知位均低）"
            ),
        ),
    ),
    (
        CrossDef(
            "mode_level_cross",
            ("resp_mode", "resp_level"),
            iff=Iff.equals("resp_valid", 1),
            description="[CK-HIT] 有效 reply 的四模式 × 有效层级 L0..L3 共 16 种组合",
        ),
        CrossDef(
            "level_n_cross",
            ("resp_level", "resp_n"),
            iff=Iff.equals("resp_valid", 1),
            description="[CK-HIT] 有效 reply 的有效层级 L0..L3 × 范围位 N 共 8 种组合",
        ),
    ),
    goal=100.0,
    description=(
        "FC-HIT / CK-HIT：观察有效/无效响应、四模式×层级×N、上下文/VMID/索引/模式3 合并边界、"
        "零/单/多命中通知与释放再探测；采样源为响应有效当拍沿前组合通知快照、实时 CSR/响应字段及沿后探测"
    ),
)


CLEAR = CoverGroupDef(
    "COV-CLEAR",
    (
        CoverPointDef(
            "flush_level",
            {"low": Bin.values(0), "high": Bin.values(1)},
            source="flush_level",
            description=(
                "[CK-CLEAR] 每个上升沿采样 io_flush 电平 0/1；低电平不强制清空，高电平在上升沿同步清全部有效位"
            ),
        ),
        CoverPointDef(
            "clear_kind",
            {"reset": Bin.values("reset"), "flush": Bin.values("flush")},
            source="clear_kind",
            iff=Iff.equals("clear_event", 1),
            description="[CK-CLEAR] 清空事件类型：异步高有效 reset 或同步上升沿 io_flush",
        ),
        CoverPointDef(
            "clear_history",
            {"only_unsent": Bin.values("only_unsent"), "has_sent": Bin.values("has_sent")},
            source="clear_history",
            iff=Iff.equals("clear_event", 1),
            description="[CK-CLEAR] 清空发生时表内历史分类：仅有未发项或存在已发(sent=1)项",
        ),
        CoverPointDef(
            "clear_compete",
            {
                "none": Bin.values("none"),
                "with_lookup_write": Bin.values("with_lookup_write"),
                "with_walk_handshake": Bin.values("with_walk_handshake"),
                "with_reply_hit": Bin.values("with_reply_hit"),
            },
            source="clear_compete",
            iff=Iff.equals("clear_event", 1),
            description=(
                "[CK-CLEAR] 清空同拍竞争分类：仅清空、同拍有效 lookup 写入、同拍 walk 握手成交、"
                "同拍有效 reply 命中；沿前组合输出与沿后无存活分别核对"
            ),
        ),
        CoverPointDef(
            "post_clear_reuse",
            {"new_key_handshake_old_silent": Bin.values(1)},
            source="post_clear_ok",
            iff=Iff.equals("post_clear_probe", 1),
            description=(
                "[CK-CLEAR] 撤销清空后探测结果：首沿新键完成分配并在下一上升沿握手，旧键不再发射或回填"
            ),
        ),
        CoverPointDef(
            "realloc_after_clear",
            {"different_slot_reused": Bin.values(0), "same_slot_reused": Bin.values(1)},
            source="same_slot_reused",
            iff=Iff.equals("realloc_probe", 1),
            description=(
                "[CK-CLEAR] 清空后重新分配相对原槽位分类：复用原槽或使用不同槽，核对同槽重分配清除旧 sent 历史"
            ),
        ),
    ),
    (
        CrossDef(
            "clear_kind_history_cross",
            ("clear_kind", "clear_history"),
            iff=Iff.equals("clear_event", 1),
            description="[CK-CLEAR] 异步 reset/同步 flush × 仅有未发项/存在已发项 的 4 种清空历史组合",
        ),
    ),
    goal=100.0,
    description=(
        "FC-CANCEL / CK-CLEAR：观察异步复位与同步冲刷清空、已发/未发历史、同拍写入/握手/命中竞争及撤销后重用；"
        "采样源为清空沿前组合输出与沿后 probe 观测、io_flush 电平和独立有效性模型"
    ),
)


GROUP_DEFS = (ENTRY, SEND, WAIT, HIT, CLEAR)


class FunctionalCoverage:
    """Sampling entry points for the five formal functional coverage groups.

    The environment/monitor owns the real DUT snapshots and calls the matching
    ``sample_*`` method once per relevant event.  Each method forwards a fully
    populated payload to its ``CoverGroup`` instance so field names, gates and
    bins stay in one definition.
    """

    def __init__(self, instance_prefix="ptwfilterentry", *, capture=True):
        self.capture = capture
        self.entry = ENTRY.instantiate(f"{instance_prefix}.COV-ENTRY", capture=capture)
        self.send = SEND.instantiate(f"{instance_prefix}.COV-SEND", capture=capture)
        self.wait = WAIT.instantiate(f"{instance_prefix}.COV-WAIT", capture=capture)
        self.hit = HIT.instantiate(f"{instance_prefix}.COV-HIT", capture=capture)
        self.clear = CLEAR.instantiate(f"{instance_prefix}.COV-CLEAR", capture=capture)
        self.groups = (self.entry, self.send, self.wait, self.hit, self.clear)

    def sample_entry(
        self,
        *,
        lookup_valid,
        reply_valid,
        walk_ready,
        flush,
        lookup_outcome,
        lookup_key_relation,
        alloc_slot=0,
        alloc_occupancy=0,
        lookup_getgpa=0,
        alloc_getgpa=0,
        same_cycle_compete="none",
    ):
        self.entry.sample(
            {
                "lookup_valid": int(lookup_valid),
                "reply_valid": int(reply_valid),
                "walk_ready": int(walk_ready),
                "flush": int(flush),
                "lookup_outcome": lookup_outcome,
                "lookup_key_relation": lookup_key_relation,
                "alloc_slot": int(alloc_slot),
                "alloc_occupancy": int(alloc_occupancy),
                "lookup_getgpa": int(lookup_getgpa),
                "alloc_getgpa": int(alloc_getgpa),
                "same_cycle_compete": same_cycle_compete,
            },
            details=False,
        )

    def sample_send(
        self,
        *,
        walk_valid,
        walk_ready,
        handshake,
        selected_slot=0,
        selected_mode=0,
        pending_count=0,
        compete_event="none",
    ):
        self.send.sample(
            {
                "walk_valid": int(walk_valid),
                "walk_ready": int(walk_ready),
                "handshake": int(handshake),
                "selected_slot": int(selected_slot),
                "selected_mode": int(selected_mode),
                "pending_count": int(pending_count),
                "compete_event": compete_event,
            },
            details=False,
        )

    def sample_wait(self, *, wait_event, ready_low_streak):
        self.wait.sample(
            {
                "wait_event": wait_event,
                "ready_low_streak": ready_low_streak,
            },
            details=False,
        )

    def sample_hit(
        self,
        *,
        resp_valid,
        resp_mode=0,
        resp_level=0,
        resp_n=0,
        resp_global=0,
        hit_count="zero",
        hit_notice="zero_hit",
        context_match="ctx_mismatch",
        vmid_boundary="not_applicable",
        l0_index="other_ignored",
        mode3_merge_case="not_mode3",
        release_probe="none",
        invalid_notice_bits=0,
    ):
        self.hit.sample(
            {
                "resp_valid": int(resp_valid),
                "resp_mode": int(resp_mode),
                "resp_level": int(resp_level),
                "resp_n": int(resp_n),
                "resp_global": int(resp_global),
                "hit_count": hit_count,
                "hit_notice": hit_notice,
                "context_match": context_match,
                "vmid_boundary": vmid_boundary,
                "l0_index": l0_index,
                "mode3_merge_case": mode3_merge_case,
                "release_probe": release_probe,
                "invalid_notice_bits": int(invalid_notice_bits),
            },
            details=False,
        )

    def sample_clear(
        self,
        *,
        flush_level,
        clear_event=0,
        clear_kind="flush",
        clear_history="only_unsent",
        clear_compete="none",
        post_clear_probe=0,
        post_clear_ok=1,
        realloc_probe=0,
        same_slot_reused=0,
    ):
        self.clear.sample(
            {
                "flush_level": int(flush_level),
                "clear_event": int(clear_event),
                "clear_kind": clear_kind,
                "clear_history": clear_history,
                "clear_compete": clear_compete,
                "post_clear_probe": int(post_clear_probe),
                "post_clear_ok": int(post_clear_ok),
                "realloc_probe": int(realloc_probe),
                "same_slot_reused": int(same_slot_reused),
            },
            details=False,
        )


def instantiate_coverage(instance_prefix="ptwfilterentry", *, capture=True):
    """Create the formal coverage groups for one run instance."""
    return FunctionalCoverage(instance_prefix, capture=capture)


__all__ = [
    "ENTRY",
    "SEND",
    "WAIT",
    "HIT",
    "CLEAR",
    "GROUP_DEFS",
    "FunctionalCoverage",
    "instantiate_coverage",
]
