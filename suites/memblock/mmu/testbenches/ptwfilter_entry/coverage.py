"""Functional coverage model for PTWFilterEntry_1.

Groups map to the verification-spec coverage bins and confirmed checkpoints:
- COV-ALLOC  -> FC-INPUT  / CK-ALLOC
- COV-SEND   -> FC-SEND   / CK-ISSUE, CK-WAIT
- COV-HIT    -> FC-RETURN / CK-RETURN
- COV-FAST   -> FC-FAST   / CK-FAST
- COV-CLEAR  -> FC-CLEAR  / CK-CLEAR

All formal groups use default capture=True and are sampled from Monitor-captured
transaction observations through the sample_* entry points declared in
SAMPLING_ENTRIES. The auxiliary self-check group uses capture=False and never
contributes to formal functional coverage.
"""

from toffee import Bin, CoverGroupDef, CoverPointDef, CrossDef, Iff


COV_ALLOC_DEF = CoverGroupDef(
    "COV-ALLOC",
    (
        CoverPointDef(
            "outcome",
            {
                "new_alloc": Bin.values("new_alloc"),
                "dup_existing": Bin.values("dup_existing"),
                "dup_same_cycle": Bin.values("dup_same_cycle"),
                "full_reject": Bin.values("full_reject"),
                "resp_suppressed": Bin.values("resp_suppressed"),
                "invalid_lane": Bin.values("invalid_lane"),
            },
            description="[CK-ALLOC] 入口评估结果：新增/存量重复/同拍重复/组满/有效响应覆盖/无效路",
        ),
        CoverPointDef(
            "lane",
            {
                "lane0": Bin.values(0),
                "lane1": Bin.values(1),
                "lane2": Bin.values(2),
                "lane3": Bin.values(3),
            },
            description="[CK-ALLOC] 观察路号 0..3（路3无外显 Ticket，经后续 Issue/Result/Notice 间接核对）",
        ),
        CoverPointDef(
            "s2xlate",
            {
                "mode0": Bin.values(0),
                "mode1": Bin.values(1),
                "mode2": Bin.values(2),
                "mode3": Bin.values(3),
            },
            description="[CK-ALLOC] 去重键的 s2xlate 模式 0..3（属性不参与去重）",
        ),
        CoverPointDef(
            "getGpa",
            {
                "getGpa_0": Bin.values(0),
                "getGpa_1": Bin.values(1),
            },
            description="[CK-ALLOC] 入口 getGpa 属性保存与回填",
        ),
        CoverPointDef(
            "fromHwPrefetch",
            {
                "prefetch_0": Bin.values(0),
                "prefetch_1": Bin.values(1),
            },
            description="[CK-ALLOC] 入口 fromHwPrefetch 属性保存与回填",
        ),
        CoverPointDef(
            "group_full",
            {
                "has_free": Bin.values(0),
                "full": Bin.values(1),
            },
            description="[CK-ALLOC] 所用组容量状态（满/有空位），full 不按本路 valid 门控",
        ),
        CoverPointDef(
            "slot_reuse",
            {
                "fresh": Bin.values(0),
                "reused": Bin.values(1),
            },
            description="[CK-ALLOC] 槽位首次使用或释放/清空后重用（新分配清除旧已发历史）",
        ),
        CoverPointDef(
            "dup_attr_diff",
            {
                "same_attr": Bin.values(0),
                "diff_attr": Bin.values(1),
            },
            description="[CK-ALLOC] 重复请求属性异同（属性不参与去重且不更新已存属性）",
        ),
    ),
    (
        CrossDef(
            "outcome_x_group_full",
            ("outcome", "group_full"),
            include=(
                ("new_alloc", "has_free"),
                ("full_reject", "full"),
                ("dup_existing", "full"),
                ("resp_suppressed", "has_free"),
            ),
            description="[CK-ALLOC] 结果×组容量交叉（满组不借位、已有匹配报满、响应覆盖抑制）",
        ),
    ),
    goal=100.0,
    description=(
        "对应 FC-INPUT / CK-ALLOC：入口分配、去重、容量与响应覆盖。"
        "观察信号/事务属性：路号、组占用与 full、s2xlate、getGpa/fromHwPrefetch、分配结果与槽重用。"
    ),
)


COV_SEND_DEF = CoverGroupDef(
    "COV-SEND",
    (
        CoverPointDef(
            "state",
            {
                "empty": Bin.values("empty"),
                "all_sent": Bin.values("all_sent"),
                "pending_wait": Bin.values("pending_wait"),
                "pending_accept": Bin.values("pending_accept"),
            },
            description="[CK-ISSUE, CK-WAIT] Issue 选择状态：空表/全已发/待发背压/待发接受",
        ),
        CoverPointDef(
            "wait_streak",
            {
                "zero": Bin.values("zero"),
                "one": Bin.values("one"),
                "two_plus": Bin.values("two_plus"),
            },
            description="[CK-WAIT] 连续 valid&&!ready 等待拍数（0/1/>=2）",
        ),
        CoverPointDef(
            "reselect",
            {
                "no_change": Bin.values("no_change"),
                "low_insert": Bin.values("low_insert"),
                "release_unsent": Bin.values("release_unsent"),
                "context_change": Bin.values("context_change"),
            },
            description="[CK-ISSUE] 等待期间候选重选原因：不变/低号插入/未发释放/仅 Context 变化",
        ),
        CoverPointDef(
            "backpressure",
            {
                "ready_low": Bin.values("ready_low"),
                "ready_high": Bin.values("ready_high"),
            },
            description="[CK-ISSUE] 目标 ready 背压状态",
        ),
        CoverPointDef(
            "accept",
            {
                "not_accepted": Bin.values("not_accepted"),
                "accepted": Bin.values("accepted"),
            },
            description="[CK-ISSUE] 上升沿是否 valid&&ready 握手",
        ),
        CoverPointDef(
            "resp_same_cycle",
            {
                "no": Bin.values("no"),
                "yes": Bin.values("yes"),
            },
            description="[CK-ISSUE] 同拍有效普通响应命中当前/待发键",
        ),
        CoverPointDef(
            "unsent_release",
            {
                "no": Bin.values("no"),
                "yes": Bin.values("yes"),
            },
            description="[CK-ISSUE] 未发项被有效普通响应释放后不再发出",
        ),
        CoverPointDef(
            "same_cycle_alloc",
            {
                "no": Bin.values("no"),
                "yes": Bin.values("yes"),
            },
            description="[CK-ISSUE] 同沿新分配不参与当拍 Issue（最快下一拍）",
        ),
        CoverPointDef(
            "context_switch",
            {
                "no": Bin.values("no"),
                "yes": Bin.values("yes"),
            },
            description="[CK-ISSUE] 实时 Context 变化不改写已存发送载荷",
        ),
    ),
    (
        CrossDef(
            "reselect_x_backpressure",
            ("reselect", "backpressure"),
            include=(
                ("no_change", "ready_low"),
                ("no_change", "ready_high"),
                ("low_insert", "ready_low"),
                ("low_insert", "ready_high"),
                ("release_unsent", "ready_low"),
                ("release_unsent", "ready_high"),
                ("context_change", "ready_low"),
                ("context_change", "ready_high"),
            ),
            description="[CK-ISSUE] 重选原因×背压交叉",
        ),
        CrossDef(
            "accept_x_resp_same_cycle",
            ("accept", "resp_same_cycle"),
            include=(
                ("not_accepted", "no"),
                ("accepted", "no"),
                ("accepted", "yes"),
                ("not_accepted", "yes"),
            ),
            description="[CK-ISSUE] 接受×同拍普通响应交叉（同沿接受并释放）",
        ),
        CrossDef(
            "state_x_wait_streak",
            ("state", "wait_streak"),
            include=(
                ("empty", "zero"),
                ("all_sent", "zero"),
                ("pending_wait", "one"),
                ("pending_wait", "two_plus"),
                ("pending_accept", "zero"),
                ("pending_accept", "two_plus"),
            ),
            description="[CK-WAIT] 选择状态×等待拍数交叉（空选择与连续两拍等待可达）",
        ),
    ),
    goal=100.0,
    description=(
        "对应 FC-SEND / CK-ISSUE, CK-WAIT：最低待发槽选择、背压等待、重选与握手接受。"
        "观察信号/事务属性：Issue valid/ready/载荷、候选重选原因、等待拍数、同拍响应与新增。"
    ),
)


COV_HIT_DEF = CoverGroupDef(
    "COV-HIT",
    (
        CoverPointDef(
            "hit_count",
            {
                "zero": Bin.values("zero"),
                "one": Bin.values("one"),
                "multi": Bin.values("multi"),
            },
            description="[CK-RETURN] 存量命中数分桶：零/单/多项（>=2 置 replay_all 并全部释放）",
        ),
        CoverPointDef(
            "mode",
            {
                "mode0": Bin.values(0),
                "mode1": Bin.values(1),
                "mode2": Bin.values(2),
                "mode3": Bin.values(3),
            },
            description="[CK-RETURN] 普通响应模式 0..3（地址源与上下文条件不同）",
        ),
        CoverPointDef(
            "level",
            {
                "level0": Bin.values(0),
                "level1": Bin.values(1),
                "level2": Bin.values(2),
                "level3": Bin.values(3),
            },
            description="[CK-RETURN] 有效层级 L=0..3（模式3 取 min(L1,L2)）",
        ),
        CoverPointDef(
            "n_flag",
            {
                "n0": Bin.values(0),
                "n1": Bin.values(1),
            },
            description="[CK-RETURN] 有效 N 放宽标志 0/1（模式3 为两级公式）",
        ),
        CoverPointDef(
            "perm_g",
            {
                "g0": Bin.values(0),
                "g1": Bin.values(1),
            },
            description="[CK-RETURN] 全局位 perm_g 0/1（模式1/3 不豁免 VMID）",
        ),
        CoverPointDef(
            "valididx",
            {
                "idx0": Bin.values(0),
                "idx1": Bin.values(1),
            },
            description="[CK-RETURN] 模式0 level0 N=0 的 valididx 检查结果 0/1",
        ),
        CoverPointDef(
            "context_switch",
            {
                "stable": Bin.values("stable"),
                "switched": Bin.values("switched"),
            },
            description="[CK-RETURN] 相邻返回间 CSR Context 切换导致同一载荷命中变化",
        ),
        CoverPointDef(
            "sent_state",
            {
                "sent": Bin.values("sent"),
                "unsent": Bin.values("unsent"),
                "mixed": Bin.values("mixed"),
                "none": Bin.values("none"),
            },
            description="[CK-RETURN] 命中存量已发/未发历史（不要求已发；未发也可被释放）",
        ),
        CoverPointDef(
            "candidate_only",
            {
                "no": Bin.values("no"),
                "yes": Bin.values("yes"),
            },
            description="[CK-RETURN] 仅命中入口候选（无存量）：抑制新增且不产生回填/提示",
        ),
        CoverPointDef(
            "flush_same_cycle",
            {
                "no": Bin.values("no"),
                "yes": Bin.values("yes"),
            },
            description="[CK-RETURN] 冲刷同拍沿前旧命中可见、沿后全部清除",
        ),
        CoverPointDef(
            "resp_valid",
            {
                "invalid": Bin.values(0),
                "valid": Bin.values(1),
            },
            description="[CK-RETURN] Reply valid 0/1（无效响应不释放不提示）",
        ),
        CoverPointDef(
            "outcome",
            {
                "hit": Bin.values("hit"),
                "nomatch": Bin.values("nomatch"),
                "mode_mismatch": Bin.values("mode_mismatch"),
                "invalid_resp": Bin.values("invalid_resp"),
                "candidate_only": Bin.values("candidate_only"),
            },
            description="[CK-RETURN] 响应结果分类：命中/零命中/模式不等/无效响应/仅候选覆盖",
        ),
    ),
    (
        CrossDef(
            "mode_x_level",
            ("mode", "level"),
            iff=Iff.equals("resp_valid", 1),
            description="[CK-RETURN] 四模式×四层级交叉（地址 A/B 与层级前缀匹配）",
        ),
        CrossDef(
            "outcome_x_sent_state",
            ("outcome", "sent_state"),
            include=(
                ("hit", "sent"),
                ("hit", "unsent"),
                ("hit", "mixed"),
                ("nomatch", "sent"),
                ("nomatch", "unsent"),
                ("candidate_only", "none"),
                ("invalid_resp", "sent"),
            ),
            description="[CK-RETURN] 结果×命中存量历史交叉（已发/未发/混合、候选-only、无效响应）",
        ),
    ),
    goal=100.0,
    description=(
        "对应 FC-RETURN / CK-RETURN：普通响应匹配、首编号/属性/replay_all 与释放集合。"
        "观察信号/事务属性：refill/hint_resp_valid/id/replay_all/属性、沿后存活、模式/层级/N/valididx/Context/已发历史/候选覆盖/冲刷同拍。"
    ),
)


COV_FAST_DEF = CoverGroupDef(
    "COV-FAST",
    (
        CoverPointDef(
            "match",
            {
                "exact_hit": Bin.values("exact_hit"),
                "diff_one_bit": Bin.values("diff_one_bit"),
                "mode_mismatch": Bin.values("mode_mismatch"),
                "no_early": Bin.values("no_early"),
            },
            description="[CK-FAST] Early 样本分类：精确/差一位/模式不等/无效",
        ),
        CoverPointDef(
            "mode",
            {
                "mode0": Bin.values(0),
                "mode1": Bin.values(1),
                "mode2": Bin.values(2),
                "mode3": Bin.values(3),
            },
            description="[CK-FAST] Early 模式 0..3（模式2 用二级 tag，其余一级拼 addr_low）",
        ),
        CoverPointDef(
            "notice_valid",
            {
                "invalid": Bin.values(0),
                "valid": Bin.values(1),
            },
            description="[CK-FAST] 次拍 Notice 有效/无效（固定一拍延迟）",
        ),
        CoverPointDef(
            "shield",
            {
                "none": Bin.values("none"),
                "flush_sample": Bin.values("flush_sample"),
                "flush_output": Bin.values("flush_output"),
                "reset_between": Bin.values("reset_between"),
            },
            description="[CK-FAST] Notice 屏蔽条件：无/采样拍冲刷/输出拍冲刷/期间异步复位",
        ),
        CoverPointDef(
            "consecutive",
            {
                "no": Bin.values("no"),
                "yes": Bin.values("yes"),
            },
            description="[CK-FAST] 连续拍 Early 采样互不串扰",
        ),
        CoverPointDef(
            "hit_state",
            {
                "sent": Bin.values("sent"),
                "unsent": Bin.values("unsent"),
            },
            description="[CK-FAST] 命中已发/未发占用槽（快速路径不改占用/已发/入口）",
        ),
        CoverPointDef(
            "release_same_cycle",
            {
                "no": Bin.values("no"),
                "yes": Bin.values("yes"),
            },
            description="[CK-FAST] 采样同拍普通响应释放该槽，次拍仍可见既有提示",
        ),
        CoverPointDef(
            "alloc_same_cycle",
            {
                "no": Bin.values("no"),
                "yes": Bin.values("yes"),
            },
            description="[CK-FAST] 采样同拍新分配不参与首次比较",
        ),
        CoverPointDef(
            "multi_hit_diag",
            {
                "single_or_none": Bin.values(0),
                "multi_hit": Bin.values(1),
            },
            weight=0,
            description="[CK-FAST] 诊断点 weight=0：多命中掩码编号逐位或（合法去重域不可达，保留 gap，不要求命中）",
        ),
    ),
    (
        CrossDef(
            "match_x_notice_valid",
            ("match", "notice_valid"),
            include=(
                ("exact_hit", "valid"),
                ("exact_hit", "invalid"),
                ("diff_one_bit", "invalid"),
                ("mode_mismatch", "invalid"),
                ("no_early", "invalid"),
            ),
            description="[CK-FAST] 样本分类×Notice 有效交叉（精确命中有效，其余无提示）",
        ),
        CrossDef(
            "shield_x_notice_valid",
            ("shield", "notice_valid"),
            include=(
                ("none", "valid"),
                ("none", "invalid"),
                ("flush_sample", "invalid"),
                ("flush_output", "invalid"),
                ("reset_between", "invalid"),
            ),
            description="[CK-FAST] 屏蔽条件×Notice 有效交叉（三种屏蔽均使 Notice 无效）",
        ),
        CrossDef(
            "match_x_release_same_cycle",
            ("match", "release_same_cycle"),
            include=(
                ("exact_hit", "yes"),
                ("exact_hit", "no"),
                ("diff_one_bit", "yes"),
                ("diff_one_bit", "no"),
            ),
            description="[CK-FAST] Early 样本×同拍普通释放交叉",
        ),
        CrossDef(
            "match_x_alloc_same_cycle",
            ("match", "alloc_same_cycle"),
            include=(
                ("exact_hit", "yes"),
                ("exact_hit", "no"),
                ("diff_one_bit", "yes"),
                ("diff_one_bit", "no"),
            ),
            description="[CK-FAST] Early 样本×同拍新分配交叉",
        ),
    ),
    goal=100.0,
    description=(
        "对应 FC-FAST / CK-FAST：Early 精确比较、一拍延迟 Notice 与冲刷/复位屏蔽。"
        "观察信号/事务属性：fastResp 样本、次拍 fastHint valid/id、屏蔽条件、连续采样、同拍释放/新增。"
    ),
)


COV_CLEAR_DEF = CoverGroupDef(
    "COV-CLEAR",
    (
        CoverPointDef(
            "event",
            {
                "async_reset": Bin.values("async_reset"),
                "flush_race": Bin.values("flush_race"),
                "reuse": Bin.values("reuse"),
            },
            description="[CK-CLEAR] 取消事件：异步复位/同步冲刷竞争/槽位重用",
        ),
        CoverPointDef(
            "occupancy",
            {
                "sent_and_unsent": Bin.values("sent_and_unsent"),
                "unsent_only": Bin.values("unsent_only"),
                "sent_only": Bin.values("sent_only"),
                "empty": Bin.values("empty"),
            },
            description="[CK-CLEAR] 取消前占用：已发与未发共存/仅未发/仅已发/空表",
        ),
        CoverPointDef(
            "same_cycle_accept",
            {
                "no": Bin.values("no"),
                "yes": Bin.values("yes"),
            },
            description="[CK-CLEAR] 冲刷同拍目标接受旧记录仍可见",
        ),
        CoverPointDef(
            "same_cycle_return",
            {
                "no": Bin.values("no"),
                "yes": Bin.values("yes"),
            },
            description="[CK-CLEAR] 冲刷同拍 Reply 旧命中仍可见、沿后取消",
        ),
        CoverPointDef(
            "same_cycle_alloc",
            {
                "no": Bin.values("no"),
                "yes": Bin.values("yes"),
            },
            description="[CK-CLEAR] 冲刷/复位同拍新增不生效",
        ),
        CoverPointDef(
            "notice_shield",
            {
                "no": Bin.values("no"),
                "yes": Bin.values("yes"),
            },
            description="[CK-CLEAR] 冲刷屏蔽当拍 Notice",
        ),
        CoverPointDef(
            "reuse_first_edge",
            {
                "no": Bin.values("no"),
                "yes": Bin.values("yes"),
            },
            description="[CK-CLEAR] 取消解除后首个无冲刷沿允许分配新请求",
        ),
        CoverPointDef(
            "reset_and_flush",
            {
                "no": Bin.values("no"),
                "yes": Bin.values("yes"),
            },
            description="[CK-CLEAR] 复位与冲刷同拍时复位优先",
        ),
    ),
    (
        CrossDef(
            "event_x_occupancy",
            ("event", "occupancy"),
            include=(
                ("async_reset", "sent_and_unsent"),
                ("async_reset", "unsent_only"),
                ("flush_race", "sent_and_unsent"),
                ("flush_race", "sent_only"),
                ("reuse", "empty"),
            ),
            description="[CK-CLEAR] 取消事件×占用历史交叉（已发与未发共存、仅未发、仅已发、重用空表）",
        ),
        CrossDef(
            "event_x_same_cycle_accept",
            ("event", "same_cycle_accept"),
            include=(
                ("flush_race", "yes"),
                ("flush_race", "no"),
                ("async_reset", "no"),
            ),
            description="[CK-CLEAR] 取消事件×同拍目标接受交叉",
        ),
        CrossDef(
            "event_x_same_cycle_return",
            ("event", "same_cycle_return"),
            include=(
                ("flush_race", "yes"),
                ("flush_race", "no"),
                ("async_reset", "no"),
            ),
            description="[CK-CLEAR] 取消事件×同拍 Reply 交叉",
        ),
        CrossDef(
            "event_x_same_cycle_alloc",
            ("event", "same_cycle_alloc"),
            include=(
                ("flush_race", "yes"),
                ("flush_race", "no"),
                ("async_reset", "yes"),
                ("async_reset", "no"),
                ("reuse", "yes"),
            ),
            description="[CK-CLEAR] 取消事件×同拍入口新增交叉",
        ),
    ),
    goal=100.0,
    description=(
        "对应 FC-CLEAR / CK-CLEAR：异步复位、同步冲刷竞争、取消边界与槽位重用。"
        "观察信号/事务属性：Issue/Result/Notice 有效位、沿前旧事件可见性、沿后占用与重用载荷/已发历史。"
    ),
)


COV_SELFTEST_DEF = CoverGroupDef(
    "COV-SELFTEST",
    (
        CoverPointDef(
            "mapping",
            {
                "bad": Bin.values(0),
                "ok": Bin.values(1),
            },
            description="辅助自检组（capture=False）：采样字段映射自检，不计入正式功能覆盖",
        ),
    ),
    goal=100.0,
    description="辅助自检组，仅用于局部采样与 report() 断言，capture=False 不进入正式功能覆盖。",
)


INSTANCE_NAMES = {
    "alloc": "ptwfilter_entry.cov_alloc",
    "send": "ptwfilter_entry.cov_send",
    "hit": "ptwfilter_entry.cov_hit",
    "fast": "ptwfilter_entry.cov_fast",
    "clear": "ptwfilter_entry.cov_clear",
    "selftest": "ptwfilter_entry.cov_selftest",
}


FORMAL_DEFS = {
    "alloc": COV_ALLOC_DEF,
    "send": COV_SEND_DEF,
    "hit": COV_HIT_DEF,
    "fast": COV_FAST_DEF,
    "clear": COV_CLEAR_DEF,
}


OBSERVATION_FIELDS = {
    "alloc": (
        "outcome",
        "lane",
        "s2xlate",
        "getGpa",
        "fromHwPrefetch",
        "group_full",
        "slot_reuse",
        "dup_attr_diff",
    ),
    "send": (
        "state",
        "wait_streak",
        "reselect",
        "backpressure",
        "accept",
        "resp_same_cycle",
        "unsent_release",
        "same_cycle_alloc",
        "context_switch",
    ),
    "hit": (
        "hit_count",
        "mode",
        "level",
        "n_flag",
        "perm_g",
        "valididx",
        "context_switch",
        "sent_state",
        "candidate_only",
        "flush_same_cycle",
        "resp_valid",
        "outcome",
    ),
    "fast": (
        "match",
        "mode",
        "notice_valid",
        "shield",
        "consecutive",
        "hit_state",
        "release_same_cycle",
        "alloc_same_cycle",
        "multi_hit_diag",
    ),
    "clear": (
        "event",
        "occupancy",
        "same_cycle_accept",
        "same_cycle_return",
        "same_cycle_alloc",
        "notice_shield",
        "reuse_first_edge",
        "reset_and_flush",
    ),
}


SAMPLING_ENTRIES = {
    "COV-ALLOC": {
        "instance": INSTANCE_NAMES["alloc"],
        "entry": "CoverageModel.sample_alloc",
        "checkpoint": "CK-ALLOC",
        "requirement": "FC-INPUT",
        "mode": "manual_monitor_sample",
        "observed": (
            "io_tlb_req_{0..3}_valid/bits_vpn/bits_s2xlate/bits_getGpa/bits_fromHwPrefetch、"
            "io_hint_req_{0..2}_id/full、沿前占用组容量与当拍 io_ptw_resp_valid 覆盖"
        ),
    },
    "COV-SEND": {
        "instance": INSTANCE_NAMES["send"],
        "entry": "CoverageModel.sample_send",
        "checkpoint": "CK-ISSUE, CK-WAIT",
        "requirement": "FC-SEND",
        "mode": "manual_monitor_sample",
        "observed": (
            "io_ptw_req_0_valid/bits_vpn/bits_s2xlate、io_ptw_req_0_ready 握手、"
            "等待拍数、重选原因、同拍 io_ptw_resp_valid 与 io_tlb_req_* 新增、CSR Context 变化"
        ),
    },
    "COV-HIT": {
        "instance": INSTANCE_NAMES["hit"],
        "entry": "CoverageModel.sample_hit",
        "checkpoint": "CK-RETURN",
        "requirement": "FC-RETURN",
        "mode": "manual_monitor_sample",
        "observed": (
            "io_ptw_resp_valid 与响应载荷、io_csr_* 当拍 Context、io_refill、"
            "io_hint_resp_valid/id/replay_all、io_getGpa/io_fromHwPrefetch（仅提示有效时比较）、"
            "沿后存活集合与 io_flush"
        ),
    },
    "COV-FAST": {
        "instance": INSTANCE_NAMES["fast"],
        "entry": "CoverageModel.sample_fast",
        "checkpoint": "CK-FAST",
        "requirement": "FC-FAST",
        "mode": "manual_monitor_sample",
        "observed": (
            "io_fastResp_valid 与 Early 载荷、次拍 io_fastHint_valid/bits_id、"
            "采样拍/输出拍 io_flush、期间 reset、同拍普通释放与入口新增"
        ),
    },
    "COV-CLEAR": {
        "instance": INSTANCE_NAMES["clear"],
        "entry": "CoverageModel.sample_clear",
        "checkpoint": "CK-CLEAR",
        "requirement": "FC-CLEAR",
        "mode": "manual_monitor_sample",
        "observed": (
            "reset 异步生效、io_flush 上升沿、沿前占用已发/未发历史、"
            "同拍 Issue 接受/Reply 命中/入口新增/Notice 屏蔽、取消后首沿重用"
        ),
    },
}


class CoverageModel:
    """Owns fresh formal and auxiliary cover-group instances for one run."""

    def __init__(self, *, run_id=None, run_metadata=None):
        self.run_id = run_id
        self.run_metadata = run_metadata
        self.alloc = COV_ALLOC_DEF.instantiate(
            INSTANCE_NAMES["alloc"], run_id=run_id, run_metadata=run_metadata
        )
        self.send = COV_SEND_DEF.instantiate(
            INSTANCE_NAMES["send"], run_id=run_id, run_metadata=run_metadata
        )
        self.hit = COV_HIT_DEF.instantiate(
            INSTANCE_NAMES["hit"], run_id=run_id, run_metadata=run_metadata
        )
        self.fast = COV_FAST_DEF.instantiate(
            INSTANCE_NAMES["fast"], run_id=run_id, run_metadata=run_metadata
        )
        self.clear = COV_CLEAR_DEF.instantiate(
            INSTANCE_NAMES["clear"], run_id=run_id, run_metadata=run_metadata
        )
        self.selftest = COV_SELFTEST_DEF.instantiate(
            INSTANCE_NAMES["selftest"], capture=False
        )
        self.groups = {
            "alloc": self.alloc,
            "send": self.send,
            "hit": self.hit,
            "fast": self.fast,
            "clear": self.clear,
        }
        self.formal_groups = dict(self.groups)
        self.auxiliary_groups = {"selftest": self.selftest}

    def sample_alloc(self, observation, metadata=None):
        return self.alloc.sample(observation, metadata=metadata)

    def sample_send(self, observation, metadata=None):
        return self.send.sample(observation, metadata=metadata)

    def sample_hit(self, observation, metadata=None):
        return self.hit.sample(observation, metadata=metadata)

    def sample_fast(self, observation, metadata=None):
        return self.fast.sample(observation, metadata=metadata)

    def sample_clear(self, observation, metadata=None):
        return self.clear.sample(observation, metadata=metadata)

    def sample_selftest(self, observation, metadata=None):
        return self.selftest.sample(observation, metadata=metadata)

    def sample_group(self, name, observation, metadata=None):
        return self.groups[name].sample(observation, metadata=metadata)

    def reset(self):
        for group in self.groups.values():
            group.reset()
        self.selftest.reset()

    def run_selftest(self):
        self.selftest.reset()
        self.sample_selftest({"mapping": 1})
        self.sample_selftest({"mapping": 0})
        report = self.selftest.report()
        self.selftest.assert_coverage(100.0)
        return report


def build_coverage(*, run_id=None, run_metadata=None):
    return CoverageModel(run_id=run_id, run_metadata=run_metadata)
