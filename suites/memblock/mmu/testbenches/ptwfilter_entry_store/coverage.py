"""PTWFilterEntry_2 functional coverage model.

The six formal groups map one-to-one to the confirmed requirements and
checkpoints in docs/spec/design/PTWFilterEntry_2.md:

    ptw_filter.alloc    <- FG-ALLOC    / R-ALLOC    / CK-ALLOC
    ptw_filter.capacity <- FG-CAPACITY / R-CAP      / CK-CAP
    ptw_filter.issue    <- FG-ISSUE    / R-ISSUE    / CK-ISSUE
    ptw_filter.return   <- FG-RETURN   / R-RETURN   / CK-RETURN
    ptw_filter.stage    <- FG-STAGE    / R-STAGE    / CK-STAGE
    ptw_filter.clear    <- FG-CLEAR    / R-CLEAR    / CK-CLEAR

The open/inferred checkpoints CK-PARENT, CK-GETGPA-GATE, CK-MATCH-FORMULA
and CK-DUP-SAME-CYCLE have no independent oracle and therefore have no
formal bins here.  Their deferred matrix cells stay gaps until the missing
contract is confirmed.

Sampling entry: the environment owns one PTWFilterCoverage instance per
test/run.  The monitor/checker consumer path calls the sample_* methods with
values taken from the same real DUT snapshot used for comparison.  Formal
groups keep capture=True; auxiliary self-check groups must use capture=False.
"""

from toffee import Bin, CoverGroupDef, CoverPointDef, CrossDef, Iff


ALLOC_DEF = CoverGroupDef(
    "ptw_filter.alloc",
    (
        CoverPointDef(
            "alloc_event",
            {
                "first_accept": Bin.values("first_accept"),
                "same_lane_dup_suppressed": Bin.values("same_lane_dup"),
                "cross_lane_dup_suppressed": Bin.values("cross_lane_dup"),
                "same_page_diff_mode": Bin.values("same_page_diff_mode"),
                "vpn_highbit_distinct": Bin.values("vpn_highbit"),
            },
            source="kind",
            description=(
                "[CK-ALLOC] S-ALLOC-FIRST-ATTR/S-ALLOC-SAME-LANE-DUP/"
                "S-ALLOC-CROSS-LANE-DUP/S-ALLOC-SAME-PAGE-DIFF-MODE/"
                "S-ALLOC-VPN-HIGHBIT 去重与键边界事件；计数来源为实际激励与独立输入"
                "历史模型对成交序列的判定"
            ),
        ),
        CoverPointDef(
            "alloc_lane",
            {"lane0": Bin.values(0), "lane1": Bin.values(1)},
            source="lane",
            iff=Iff.equals("accepted", True),
            description=(
                "[CK-ALLOC] 已接受/成交请求所属槽组（路0槽0-3、路1槽4-7）；"
                "由实际成交键反查其输入路"
            ),
        ),
        CoverPointDef(
            "alloc_resp_gpa",
            {"gpa0": Bin.values(0), "gpa1": Bin.values(1)},
            source="resp_getGpa",
            iff=Iff.equals("kind", "resp"),
            description=(
                "[CK-ALLOC] 匹配响应沿实测 io_getGpa（首笔 getGpa 属性）；"
                "在 io_ptw_resp_valid=1 且 io_refill=1 的采样沿计数"
            ),
        ),
        CoverPointDef(
            "alloc_resp_prefetch",
            {"prefetch0": Bin.values(0), "prefetch1": Bin.values(1)},
            source="resp_prefetch",
            iff=Iff.equals("kind", "resp"),
            description=(
                "[CK-ALLOC] 匹配响应沿实测 io_fromHwPrefetch（首笔 fromHwPrefetch "
                "属性）；在 io_ptw_resp_valid=1 且 io_refill=1 的采样沿计数"
            ),
        ),
    ),
    goal=100.0,
    description=(
        "FG-ALLOC / R-ALLOC：按 (vpn[37:0], s2xlate[1:0]) 去重并保留首笔 "
        "getGpa/fromHwPrefetch。采样来源为实际输入激励、成交序列及匹配响应沿的 "
        "io_getGpa/io_fromHwPrefetch 输出。"
    ),
)


CAPACITY_DEF = CoverGroupDef(
    "ptw_filter.capacity",
    (
        CoverPointDef(
            "cap_event",
            {
                "empty_accept": Bin.values("empty_accept"),
                "fill_accept": Bin.values("fill_accept"),
                "last_slot_accept": Bin.values("last_slot_accept"),
                "lowest_free_reuse": Bin.values("lowest_free_reuse"),
                "overflow_suppress": Bin.values("overflow_suppress"),
                "same_cycle_release_retry_suppress": Bin.values(
                    "same_cycle_retry_suppress"
                ),
                "next_cycle_retry_accept": Bin.values("next_cycle_retry_accept"),
                "lane_isolation_accept": Bin.values("isolation_accept"),
            },
            source="kind",
            description=(
                "[CK-CAP] S-CAP-LANE0-FILL-OVERFLOW/S-CAP-LANE1-FILL-OVERFLOW/"
                "S-CAP-LOWEST-FREE/S-CAP-SAME-CYCLE-RELEASE-RETRY 容量边界事件；"
                "计数来源为实际输入历史与独立逐拍占用模型的判定"
            ),
        ),
        CoverPointDef(
            "cap_accept_lane",
            {"lane0": Bin.values(0), "lane1": Bin.values(1)},
            source="lane",
            iff=Iff.equals("accepted", True),
            description=(
                "[CK-CAP] 按路接受请求的槽组（路0槽0-3、路1槽4-7）；由实际接受/"
                "成交键反查其输入路"
            ),
        ),
        CoverPointDef(
            "cap_overflow_lane",
            {"lane0": Bin.values(0), "lane1": Bin.values(1)},
            source="lane",
            iff=Iff.equals("kind", "overflow_suppress"),
            description=(
                "[CK-CAP] 按路溢出抑制事件（路0第5键、路1第5键）；计数来源为实际"
                "驱动序列与独立占用模型"
            ),
        ),
    ),
    goal=100.0,
    description=(
        "FG-CAPACITY / R-CAP：路0槽0-3、路1槽4-7容量各4，按组最低空槽分配且不借"
        "他组空间，同拍释放与新分配按旧占用处理。采样来源为实际输入激励、成交序列"
        "与占用模型判定。"
    ),
)


ISSUE_DEF = CoverGroupDef(
    "ptw_filter.issue",
    (
        CoverPointDef(
            "issue_event",
            {
                "handshake": Bin.values("handshake"),
                "wait_ready0_valid1": Bin.values("wait_ready0_valid1"),
                "reselect_lower_slot": Bin.values("reselect_lower_slot"),
                "new_alloc_not_same_edge": Bin.values("new_alloc_not_same_edge"),
                "handshake_after_new_alloc": Bin.values("handshake_after_new_alloc"),
                "dup_while_unreturned_no_valid": Bin.values(
                    "dup_while_unreturned_no_valid"
                ),
            },
            source="kind",
            description=(
                "[CK-ISSUE] S-ISSUE-WAIT-RESELECT/S-ISSUE-NEW-ALLOC-TIMING/"
                "S-ISSUE-DUP-WHILE-UNRETURNED 发射握手与待发槽重选事件；计数来源为"
                "实际采样沿的 io_ptw_req_0_valid/io_ptw_req_0_ready 与成交序列"
            ),
        ),
        CoverPointDef(
            "issue_lane",
            {"lane0": Bin.values(0), "lane1": Bin.values(1)},
            source="lane",
            iff=Iff.equals("kind", "handshake"),
            description=(
                "[CK-ISSUE] 实际 valid&&ready 成交沿请求所属槽组；由成交键的输入路"
                "与槽序反查（路0槽0-3、路1槽4-7）"
            ),
        ),
    ),
    goal=100.0,
    description=(
        "FG-ISSUE / R-ISSUE：待发槽取最低槽候选，等待不记成交，新分配沿后才参与"
        "发射，未返回重复输入不再成交。采样来源为实际发射握手沿与待发候选序列。"
    ),
)


RETURN_DEF = CoverGroupDef(
    "ptw_filter.return",
    (
        CoverPointDef(
            "return_outcome",
            {
                "asid_mismatch_low": Bin.values("asid_mismatch_low"),
                "asid_mismatch_high": Bin.values("asid_mismatch_high"),
                "asid_match": Bin.values("asid_match"),
                "global_exempt": Bin.values("global_exempt"),
                "tag_mismatch": Bin.values("tag_mismatch"),
                "tag_match": Bin.values("tag_match"),
                "valididx_neighbor_mismatch": Bin.values(
                    "valididx_neighbor_mismatch"
                ),
                "valididx_match": Bin.values("valididx_match"),
                "unsent_release": Bin.values("unsent_release"),
                "post_release_no_match": Bin.values("post_release_no_match"),
                "reissue_after_release": Bin.values("reissue_after_release"),
            },
            source="kind",
            description=(
                "[CK-RETURN] S-RETURN-MODE0-ASID/S-RETURN-MODE0-GLOBAL/"
                "S-RETURN-MODE0-TAG-LEVEL0/S-RETURN-MODE0-VALIDIDX/"
                "S-RETURN-RELEASE-UNSENT-RETRY/S-RETURN-RELEASE-AT-EDGE 模式0响应"
                "匹配/释放结果域；计数来源为 io_ptw_resp_valid=1 采样沿的 io_refill "
                "与独立匹配模型判定"
            ),
        ),
        CoverPointDef(
            "return_resp_mode",
            {"mode0": Bin.values(0)},
            source="resp_mode",
            description=(
                "[CK-RETURN] 实际响应 io_ptw_resp_bits_s2xlate（已确认的模式0）；"
                "模式1/3 因 R-MATCH-PARENT open 未设正式箱"
            ),
        ),
        CoverPointDef(
            "return_getGpa",
            {"gpa0": Bin.values(0), "gpa1": Bin.values(1)},
            source="resp_getGpa",
            iff=Iff.equals("released", True),
            description=(
                "[CK-RETURN] io_refill=1 匹配释放沿实测 io_getGpa；计数来源为真实"
                "DUT 响应输出"
            ),
        ),
        CoverPointDef(
            "return_prefetch",
            {"prefetch0": Bin.values(0), "prefetch1": Bin.values(1)},
            source="resp_prefetch",
            iff=Iff.equals("released", True),
            description=(
                "[CK-RETURN] io_refill=1 匹配释放沿实测 io_fromHwPrefetch；计数"
                "来源为真实 DUT 响应输出"
            ),
        ),
        CoverPointDef(
            "return_release_state",
            {"unsent_item": Bin.values(0), "sent_item": Bin.values(1)},
            source="item_sent",
            iff=Iff.equals("released", True),
            description=(
                "[CK-RETURN] 被匹配释放条目在沿前记录中的发送状态（已发/未发送均可"
                "被释放）；计数来源为实际释放与独立在途表"
            ),
        ),
    ),
    goal=100.0,
    description=(
        "FG-RETURN / R-RETURN：模式0按 ASID（非全局）或 perm_g、tag/level/valididx/"
        "addr_low 匹配响应并释放，输出 refill/getGpa/fromHwPrefetch，释放后可重投。"
        "采样来源为响应采样沿的 io_refill/io_getGpa/io_fromHwPrefetch 与释放记录。"
    ),
)


STAGE_DEF = CoverGroupDef(
    "ptw_filter.stage",
    (
        CoverPointDef(
            "stage_outcome",
            {
                "mode2_ignores_s1": Bin.values("mode2_ignores_s1"),
                "s2_tag_mismatch": Bin.values("s2_tag_mismatch"),
                "s2_tag_match": Bin.values("s2_tag_match"),
                "vmid_mismatch": Bin.values("vmid_mismatch"),
                "vmid_match": Bin.values("vmid_match"),
                "multihit_lowest_attr": Bin.values("multihit_lowest_attr"),
                "multihit_release_all": Bin.values("multihit_release_all"),
                "multihit_repeat_no_match": Bin.values("multihit_repeat_no_match"),
            },
            source="kind",
            description=(
                "[CK-STAGE] S-STAGE-MODE2-IGNORES-S1/S-STAGE-MODE2-S2-TAG-MISMATCH/"
                "S-STAGE-MODE2-VMID-MISMATCH/S-STAGE-MULTIHIT-LOWEST 模式2二级页"
                "匹配与多命中结果域；计数来源为 io_ptw_resp_valid=1 采样沿的 "
                "io_refill 与独立匹配/占用模型"
            ),
        ),
        CoverPointDef(
            "stage_resp_mode",
            {"mode2": Bin.values(2)},
            source="resp_mode",
            description=(
                "[CK-STAGE] 实际响应 io_ptw_resp_bits_s2xlate（已确认的模式2）；"
                "计数来源为真实 DUT 响应输入"
            ),
        ),
        CoverPointDef(
            "stage_hit_count",
            {"single": Bin.values(1), "multi": Bin.range(2, 8)},
            source="hit_count",
            iff=Iff.equals("released", True),
            description=(
                "[CK-STAGE] 匹配响应沿前模型计算的命中槽数（单命中/多命中）；计数"
                "来源为实际释放与独立槽序匹配模型"
            ),
        ),
        CoverPointDef(
            "stage_lowest_attr",
            {"lowest_gpa1_prefetch0": Bin.values(1)},
            source="lowest_attr",
            iff=Iff.equals("kind", "multihit_lowest_attr"),
            description=(
                "[CK-STAGE] 多命中取最低命中槽属性；计数来源为多命中 io_refill=1 沿"
                "实测 io_getGpa 与 io_fromHwPrefetch 组合 (getGpa | prefetch<<1)"
            ),
        ),
    ),
    goal=100.0,
    description=(
        "FG-STAGE / R-STAGE：模式2仅按二级页范围与 VMID 匹配，只改一级标签不改变"
        "模式2结果，多命中取最低命中槽属性并释放所有命中槽。采样来源为模式2响应"
        "采样沿的 io_refill/io_getGpa/io_fromHwPrefetch 与释放记录。"
    ),
)


CLEAR_DEF = CoverGroupDef(
    "ptw_filter.clear",
    (
        CoverPointDef(
            "clear_event",
            {
                "flush_pending_pre_visible": Bin.values("flush_pending_pre_visible"),
                "flush_pending_post_clear": Bin.values("flush_pending_post_clear"),
                "flush_sent_cleared": Bin.values("flush_sent_cleared"),
                "flush_pending_cleared": Bin.values("flush_pending_cleared"),
                "reset_between_edges_clear": Bin.values("reset_between_edges_clear"),
                "reset_sent_cleared": Bin.values("reset_sent_cleared"),
                "reset_idle_no_req": Bin.values("reset_idle_no_req"),
            },
            source="kind",
            description=(
                "[CK-CLEAR] S-CLEAR-FLUSH-PENDING-RECOVERY/"
                "S-CLEAR-FLUSH-SENT-AND-PENDING/S-CLEAR-RESET-BETWEEN-EDGES/"
                "S-CLEAR-RESET-SENT 清除边界事件；计数来源为 io_flush/io_reset 施加"
                "前后实际采样沿的 io_ptw_req_0_valid 与旧响应 io_refill"
            ),
        ),
        CoverPointDef(
            "clear_recovery",
            {
                "flush_new_key_accept": Bin.values("flush_new_key_accept"),
                "flush_reissue_accept": Bin.values("flush_reissue_accept"),
                "reset_new_key_accept": Bin.values("reset_new_key_accept"),
                "reset_reissue_accept": Bin.values("reset_reissue_accept"),
            },
            source="kind",
            description=(
                "[CK-CLEAR] 取消后恢复事件（flush/reset 后新键接受与旧键重投成交）；"
                "计数来源为取消后实际成交序列"
            ),
        ),
        CoverPointDef(
            "clear_source",
            {"flush": Bin.values("flush"), "reset": Bin.values("reset")},
            source="clear_source",
            iff=Iff("clear_source", ("flush", "reset")),
            description=(
                "[CK-CLEAR] 实际施加的取消来源（io_flush 或 io_reset）；计数来源为"
                "真实控制输入"
            ),
        ),
        CoverPointDef(
            "clear_entry_state",
            {"sent": Bin.values("sent"), "pending": Bin.values("pending")},
            source="entry_state",
            iff=Iff("entry_state", ("sent", "pending")),
            description=(
                "[CK-CLEAR] 被清除条目在沿前记录中的发送状态（已发/待发）；计数"
                "来源为独立占用/sent 表"
            ),
        ),
    ),
    (
        CrossDef(
            "clear_source_x_entry",
            ("clear_source", "clear_entry_state"),
            iff=Iff("clear_source", ("flush", "reset")),
            description=(
                "[CK-CLEAR] 清除来源 × 条目状态（flush/reset × 已发/待发）；计数"
                "来源为实际取消操作与独立占用/sent 表"
            ),
        ),
    ),
    goal=100.0,
    description=(
        "FG-CLEAR / R-CLEAR：flush 在采样沿清占用且沿前输出可见，异步复位清有效，"
        "释放后空拍无请求、新键可接受。采样来源为取消控制输入、沿前后 "
        "io_ptw_req_0_valid 与旧响应 io_refill。"
    ),
)


FORMAL_DEFINITIONS = {
    "alloc": ALLOC_DEF,
    "capacity": CAPACITY_DEF,
    "issue": ISSUE_DEF,
    "return": RETURN_DEF,
    "stage": STAGE_DEF,
    "clear": CLEAR_DEF,
}

FORMAL_GROUP_CKS = {
    "alloc": ("CK-ALLOC", "FG-ALLOC", "R-ALLOC"),
    "capacity": ("CK-CAP", "FG-CAPACITY", "R-CAP"),
    "issue": ("CK-ISSUE", "FG-ISSUE", "R-ISSUE"),
    "return": ("CK-RETURN", "FG-RETURN", "R-RETURN"),
    "stage": ("CK-STAGE", "FG-STAGE", "R-STAGE"),
    "clear": ("CK-CLEAR", "FG-CLEAR", "R-CLEAR"),
}


class PTWFilterCoverage:
    """Per-run formal coverage handle used by the environment consumer path."""

    def __init__(self, prefix: str = "ptw_filter"):
        self.alloc = ALLOC_DEF.instantiate(f"{prefix}.alloc", capture=True)
        self.capacity = CAPACITY_DEF.instantiate(f"{prefix}.capacity", capture=True)
        self.issue = ISSUE_DEF.instantiate(f"{prefix}.issue", capture=True)
        self.return_ = RETURN_DEF.instantiate(f"{prefix}.return", capture=True)
        self.stage = STAGE_DEF.instantiate(f"{prefix}.stage", capture=True)
        self.clear = CLEAR_DEF.instantiate(f"{prefix}.clear", capture=True)
        self.groups = {
            "alloc": self.alloc,
            "capacity": self.capacity,
            "issue": self.issue,
            "return": self.return_,
            "stage": self.stage,
            "clear": self.clear,
        }

    def sample_alloc(
        self,
        *,
        kind: str,
        lane: int = 0,
        s2xlate: int = 0,
        vpn_bit37: int = 0,
        accepted: bool = False,
        resp_getGpa: int = 0,
        resp_prefetch: int = 0,
    ):
        """Sample one CK-ALLOC observation from the real DUT/transaction snapshot."""
        return self.alloc.sample(
            {
                "kind": kind,
                "lane": lane,
                "s2xlate": s2xlate,
                "vpn_bit37": vpn_bit37,
                "accepted": accepted,
                "resp_getGpa": resp_getGpa,
                "resp_prefetch": resp_prefetch,
            }
        )

    def sample_capacity(
        self,
        *,
        kind: str,
        lane: int = 0,
        accepted: bool = False,
    ):
        """Sample one CK-CAP observation from the real DUT/transaction snapshot."""
        return self.capacity.sample(
            {
                "kind": kind,
                "lane": lane,
                "accepted": accepted,
            }
        )

    def sample_issue(self, *, kind: str, lane: int = 0):
        """Sample one CK-ISSUE observation from the real DUT/transaction snapshot."""
        return self.issue.sample(
            {
                "kind": kind,
                "lane": lane,
            }
        )

    def sample_return(
        self,
        *,
        kind: str,
        resp_mode: int = 0,
        released: bool = False,
        resp_getGpa: int = 0,
        resp_prefetch: int = 0,
        item_sent: int = 0,
    ):
        """Sample one CK-RETURN observation from the real DUT/transaction snapshot."""
        return self.return_.sample(
            {
                "kind": kind,
                "resp_mode": resp_mode,
                "released": released,
                "resp_getGpa": resp_getGpa,
                "resp_prefetch": resp_prefetch,
                "item_sent": item_sent,
            }
        )

    def sample_stage(
        self,
        *,
        kind: str,
        resp_mode: int = 2,
        released: bool = False,
        hit_count: int = 0,
        lowest_attr: int = 0,
    ):
        """Sample one CK-STAGE observation from the real DUT/transaction snapshot."""
        return self.stage.sample(
            {
                "kind": kind,
                "resp_mode": resp_mode,
                "released": released,
                "hit_count": hit_count,
                "lowest_attr": lowest_attr,
            }
        )

    def sample_clear(
        self,
        *,
        kind: str,
        clear_source: str = "none",
        entry_state: str = "none",
    ):
        """Sample one CK-CLEAR observation from the real DUT/transaction snapshot."""
        return self.clear.sample(
            {
                "kind": kind,
                "clear_source": clear_source,
                "entry_state": entry_state,
            }
        )

    def report(self):
        """Return local reports for every formal group."""
        return {name: group.report() for name, group in self.groups.items()}


def instantiate_formal(prefix: str = "ptw_filter") -> PTWFilterCoverage:
    """Create one isolated set of formal coverage groups for a single run."""
    return PTWFilterCoverage(prefix)


SELF_CHECK_DEF = CoverGroupDef(
    "ptw_filter.self_check",
    (
        CoverPointDef(
            "route",
            {"hit": Bin.values(1)},
            source="route",
            description="辅助自检组：局部采样路由断言，capture=False 不计入正式功能覆盖",
        ),
    ),
    goal=100.0,
    description="辅助自检组定义，仅用于自检局部采样与 report() 断言，正式功能覆盖以同轮功能覆盖 JSON 为准。",
)


def instantiate_self_check(name: str = "ptw_filter.self_check"):
    """Instantiate the auxiliary self-check group with capture=False."""
    return SELF_CHECK_DEF.instantiate(name, capture=False)
