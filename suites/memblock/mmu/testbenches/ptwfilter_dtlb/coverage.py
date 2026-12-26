"""PTWFilter_1 functional coverage model and sampling interface.

Formal coverage groups are grouped by requirement family (FG/FC/CK) and match
the design-spec COV targets (COV-IN, COV-SEND, COV-WAIT, COV-FILL, COV-CLEAR).
Every coverage point and cross description starts with its CK association so
the model stays traceable to docs/spec/design/PTWFilter_1.md and the planned
units in docs/spec/verification/PTWFilter_1.md.

Sampling contract (declared here, wired by the environment/monitor stages):
- All groups are sampled transactionally from immutable monitor snapshots in
  the same consumption path that performs the independent comparison.
- `PTWFilterCoverage` instantiates every formal group with capture=True so the
  functional coverage JSON of a run contains all formal groups.
- One group uses one sampling entry; the helper methods below take normalized
  observation attributes (already captured at the specified sample phase) and
  forward them to `CoverGroup.sample(details=False)`.
- Unused attributes for a given helper call receive an unmatched sentinel so a
  sample never omits a declared point key. Only values named in the point bins
  count as hits.
- Deferred/gap units (M-FILL-HINT-ORDER / OB-03 / OB-04, M-LINK-PEER /
  OPEN-LINK, M-EPOCH-STALE / OPEN-EPOCH) have no formal hit target here.
"""

from toffee import Bin, CoverGroupDef, CoverPointDef, CrossDef

_NOT_APPLICABLE = "not_applicable"

COV_IN_SUBMIT = CoverGroupDef(
    "cov_in_submit",
    (
        CoverPointDef(
            "submit_lane",
            {
                "lane0": Bin.values(0),
                "lane1": Bin.values(1),
                "lane2": Bin.values(2),
                "lane3": Bin.values(3),
                "lane4": Bin.values(4),
                "lane5": Bin.values(5),
                "lane6": Bin.values(6),
                "lane7": Bin.values(7),
                "lane8": Bin.values(8),
            },
            description="[CK-ENV] 合法有效提交沿的九路路号 0..8；采样入口：输入监视器在每个 io_tlb_req_N_valid 有效沿逐路快照 (COV-IN, M-ENV-LEGAL)",
        ),
        CoverPointDef(
            "submit_mode",
            {
                "mode0": Bin.values(0),
                "mode1": Bin.values(1),
                "mode2": Bin.values(2),
                "mode3": Bin.values(3),
            },
            description="[CK-ENV] 合法有效提交沿的 2 位翻译模式 0..3；采样入口：同一提交沿快照的 bits_s2xlate (COV-IN, M-ENV-LEGAL)",
        ),
    ),
    crosses=(
        CrossDef(
            "lane_x_mode",
            ("submit_lane", "submit_mode"),
            description="[CK-ENV] 九路×四模式合法提交交叉，每路每模式至少一次；复位期提交不采样 (COV-IN, M-ENV-LEGAL)",
        ),
    ),
    goal=100.0,
    description="COV-IN: 合法提交路号×模式覆盖；对应 FG-API / FC-INPUT / CK-ENV。",
)

COV_ENV_RESET = CoverGroupDef(
    "cov_env_reset",
    (
        CoverPointDef(
            "reset_window",
            {
                "quiet_hold": Bin.values("quiet_hold"),
                "two_clean_edges": Bin.values("two_clean_edges"),
            },
            description="[CK-ENV] 复位期 ctx 事件与业务 valid 全低并保持至少两个干净上升沿；采样入口：环境复位监视器在静默复位窗口及释放沿记录 (M-ENV-RESET)",
        ),
    ),
    goal=100.0,
    description="CK-ENV 复位静默与干净沿观察；对应 FG-API / FC-INPUT。",
)

COV_ENV_LEGAL = CoverGroupDef(
    "cov_env_legal",
    (
        CoverPointDef(
            "legal_input_class",
            {
                "submit": Bin.values("submit"),
                "reply": Bin.values("reply"),
                "ctx": Bin.values("ctx"),
                "walk_ready": Bin.values("walk_ready"),
            },
            description="[CK-ENV] 合法输入域各类有效字段的采样沿检查：提交、返回、控制事件、walk ready；采样入口：输入日志逐沿快照 (M-ENV-LEGAL)",
        ),
        CoverPointDef(
            "prior_hit_state",
            {
                "no_prior_hit": Bin.values("no_prior_hit"),
                "after_hit": Bin.values("after_hit"),
            },
            description="[CK-ENV] 输出是否命中不作为合法输入前置：无历史命中与已出现命中后均可施加合法激励；采样入口：输入监视器记录施加时刻的历史命中状态 (M-ENV-NOHITPRECOND)",
        ),
    ),
    goal=100.0,
    description="CK-ENV 合法输入域纪律；对应 FG-API / FC-INPUT。",
)

COV_SEND_ALLOC = CoverGroupDef(
    "cov_send_alloc",
    (
        CoverPointDef(
            "alloc_partition",
            {
                "A_lane0": Bin.values("A_lane0"),
                "A_lane1": Bin.values("A_lane1"),
                "A_lane2": Bin.values("A_lane2"),
                "A_lane3": Bin.values("A_lane3"),
                "B_lane0": Bin.values("B_lane0"),
                "B_lane1": Bin.values("B_lane1"),
                "C_lane0": Bin.values("C_lane0"),
                "C_lane1": Bin.values("C_lane1"),
                "C_lane2": Bin.values("C_lane2"),
            },
            description="[CK-SEND] 固定分区（A 通道0-3、B 通道4-5、C 通道6-8）分别发生分配尝试；采样入口：提交沿独立分区记分板与 A 前三路 hint_req 快照 (M-SEND-SLOTMAP, M-SEND-PARALLEL)",
        ),
        CoverPointDef(
            "alloc_result",
            {
                "new_slot": Bin.values("new_slot"),
                "same_group_duplicate": Bin.values("same_group_duplicate"),
                "same_tick_low_lane_suppress": Bin.values("same_tick_low_lane_suppress"),
                "same_tick_low_lane_full_suppress": Bin.values("same_tick_low_lane_full_suppress"),
                "cross_group_same_key": Bin.values("cross_group_same_key"),
                "return_overlap_blocked": Bin.values("return_overlap_blocked"),
                "parallel_multi_partition_write": Bin.values("parallel_multi_partition_write"),
            },
            description="[CK-SEND] 入口过滤结果：新键分配/同组重复合并/同拍低路抑制(含低路分区满)/跨组同键独立/被寄存返回覆盖拦截/多分区并行写；采样入口：提交沿输入历史记分板与 hint_req 快照 (M-SEND-DEDUP-SAME, M-SEND-DEDUP-CROSS, M-SEND-RETOVERLAP, M-SEND-PARALLEL)",
        ),
        CoverPointDef(
            "slot_number",
            {
                "slot_0_3": Bin.range(0, 3),
                "slot_4_7": Bin.range(4, 7),
                "slot_8_11": Bin.range(8, 11),
                "slot_12_15": Bin.range(12, 15),
            },
            description="[CK-SEND] 分配得到的组内最低空槽编号分段（0..15）；采样入口：A 前三路 hint_req_id 与独立分区模型槽号 (M-SEND-SLOTMAP, M-SEND-PARALLEL)",
        ),
        CoverPointDef(
            "get_gpa",
            {
                "gpa0": Bin.values(0),
                "gpa1": Bin.values(1),
            },
            description="[CK-SEND] 新分配槽锁存的 getGpa 属性；采样入口：合法提交 bits_getGpa 与后续回填组级属性 (M-SEND-PROPS)",
        ),
        CoverPointDef(
            "from_hw_prefetch",
            {
                "prefetch0": Bin.values(0),
                "prefetch1": Bin.values(1),
            },
            description="[CK-SEND] 新分配槽锁存的 fromHwPrefetch 属性；采样入口：合法提交 bits_fromHwPrefetch 与后续回填属性 (M-SEND-PROPS)",
        ),
        CoverPointDef(
            "hint_req_outcome",
            {
                "alloc_id": Bin.values("alloc_id"),
                "match_id": Bin.values("match_id"),
                "full": Bin.values("full"),
                "no_hint_other_lane": Bin.values("no_hint_other_lane"),
            },
            description="[CK-SEND] A 前三路 hint_req 下一拍给出分配编号/匹配编号/full（full 含分区满或返回覆盖，不能当成功确认），同拍重复沿用前路选择；其余六路无请求提示；采样入口：提交后一拍 hint_req_id/full 与提交历史对齐 (M-HINT-REQ-ID, M-HINT-REQ-FULL, M-HINT-REQ-OTHERS)",
        ),
        CoverPointDef(
            "hint_req_lane",
            {
                "ch0": Bin.values("ch0"),
                "ch1": Bin.values("ch1"),
                "ch2": Bin.values("ch2"),
            },
            description="[CK-SEND] A 前三路请求提示通道 0/1/2 的编号与 full 观察；采样入口：提交后一拍 io_hint_req_0/1/2_id/full (M-HINT-REQ-ID, M-HINT-REQ-FULL)",
        ),
    ),
    crosses=(
        CrossDef(
            "props_x",
            ("get_gpa", "from_hw_prefetch"),
            description="[CK-SEND] 槽属性 getGpa×fromHwPrefetch 四组合均锁存并在后续回填体现 (M-SEND-PROPS)",
        ),
        CrossDef(
            "hint_lane_x_outcome",
            ("hint_req_lane", "hint_req_outcome"),
            include=(
                ("ch0", "alloc_id"), ("ch0", "match_id"), ("ch0", "full"),
                ("ch1", "alloc_id"), ("ch1", "match_id"), ("ch1", "full"),
                ("ch2", "alloc_id"), ("ch2", "match_id"), ("ch2", "full"),
            ),
            description="[CK-SEND] 请求提示通道×编号/full 合法交叉，覆盖每路分配编号、匹配编号与满提示 (M-HINT-REQ-ID, M-HINT-REQ-FULL)",
        ),
    ),
    goal=100.0,
    description="COV-SEND/CK-SEND 分配侧：去重、分区、槽号、属性与 A 请求提示；对应 FG-CORE / FC-SEND。",
)

COV_SEND_ISSUE = CoverGroupDef(
    "cov_send_issue",
    (
        CoverPointDef(
            "winner_group",
            {
                "A": Bin.values("A"),
                "B": Bin.values("B"),
                "C": Bin.values("C"),
            },
            description="[CK-SEND] walk 握手接受时胜出的组 A/B/C，每组需胜出；采样入口：io_ptw_req_0_valid && ready 握手沿的 bits_vpn/bits_s2xlate 与独立槽模型 (COV-SEND, M-SEND-HANDSHAKE)",
        ),
        CoverPointDef(
            "contention",
            {
                "single_group": Bin.values("single_group"),
                "two_groups": Bin.values("two_groups"),
                "three_groups": Bin.values("three_groups"),
            },
            description="[CK-SEND] walk 握手沿具有未发送候选的组数（竞争历史），忽略未接受拍；采样入口：同一握手沿的独立待发集合快照 (COV-SEND, M-SEND-RR-ORDER)",
        ),
        CoverPointDef(
            "intra_group_order",
            {
                "lowest_unsent_slot": Bin.values("lowest_unsent_slot"),
                "sent_slot_skipped": Bin.values("sent_slot_skipped"),
            },
            description="[CK-SEND] 组内始终取最低编号未发送候选；已握手槽退出待发集合但仍占用（跳过已发低槽的非 FIFO 选择）；采样入口：握手沿独立槽 sent 历史与输出键快照 (M-SEND-GROUP-LOWEST, M-SEND-OCCUPY)",
        ),
        CoverPointDef(
            "rr_order",
            {
                "reset_first_b_c_a": Bin.values("reset_first_b_c_a"),
                "continuous_rotation": Bin.values("continuous_rotation"),
            },
            description="[CK-SEND] 组间轮询：复位后三组首次竞争顺序 B、C、A，持续竞争按成功握手轮转；采样入口：握手沿胜者组与独立轮询历史模型 (M-SEND-RR-ORDER)",
        ),
        CoverPointDef(
            "handshake_accept",
            {
                "accepted": Bin.values("accepted"),
            },
            description="[CK-SEND] 仅 walk 的 valid 与 ready 同沿为目标接受且每拍至多一笔；采样入口：握手沿快照计数 (M-SEND-HANDSHAKE, COV-SEND)",
        ),
    ),
    crosses=(
        CrossDef(
            "winner_x_contention",
            ("winner_group", "contention"),
            description="[CK-SEND] 胜者组×竞争组数交叉，A/B/C 各组在单组、两组、三组竞争历史下均胜出 (COV-SEND, M-SEND-RR-ORDER)",
        ),
    ),
    goal=100.0,
    description="COV-SEND/CK-SEND 发射侧：组内最低未发送槽、组间轮询与握手接受；对应 FG-CORE / FC-SEND。",
)

COV_WAIT = CoverGroupDef(
    "cov_wait",
    (
        CoverPointDef(
            "wait_kind",
            {
                "empty": Bin.values("empty"),
                "full": Bin.values("full"),
                "continuous_wait": Bin.values("continuous_wait"),
                "reselect": Bin.values("reselect"),
            },
            description="[CK-WAIT] 空表无候选、满分区提交、有效未就绪连续等待、等待中候选改选四箱，不以完成作条件；采样入口：各等待/满/改选观察沿快照 (COV-WAIT, M-WAIT-EMPTY, M-WAIT-FULL, M-WAIT-BACKPRESSURE, M-WAIT-RESELECT)",
        ),
        CoverPointDef(
            "occupancy",
            {
                "empty": Bin.values("empty"),
                "partial": Bin.values("partial"),
                "full": Bin.values("full"),
            },
            description="[CK-WAIT] 等待/提交观察沿的分区槽占用状态（空/部分/满）；采样入口：独立分区记分板占用快照 (COV-WAIT 槽占用×新增键, M-WAIT-FULL)",
        ),
        CoverPointDef(
            "new_key_event",
            {
                "new_alloc": Bin.values("new_alloc"),
                "dup_merge": Bin.values("dup_merge"),
                "full_reject": Bin.values("full_reject"),
                "reselect_lower_slot": Bin.values("reselect_lower_slot"),
            },
            description="[CK-WAIT] 等待或满分区期间新增键结果：新分配/重复合并/满拒绝/更低号改选；采样入口：提交沿独立分区与候选快照 (COV-WAIT 槽占用×新增键, M-WAIT-FULL, M-WAIT-RESELECT)",
        ),
        CoverPointDef(
            "backpressure",
            {
                "valid_ready_low": Bin.values("valid_ready_low"),
                "candidate_set_unchanged": Bin.values("candidate_set_unchanged"),
                "wait_then_accept": Bin.values("wait_then_accept"),
            },
            description="[CK-WAIT] walk valid 且 ready 低、候选集不变时输出保持、等待不置已发送且恢复后接受；采样入口：背压逐拍快照与恢复握手沿 (M-WAIT-BACKPRESSURE, M-WAIT-RECOVER)",
        ),
        CoverPointDef(
            "reselect_cause",
            {
                "new_lower_slot": Bin.values("new_lower_slot"),
                "other_group_arrived": Bin.values("other_group_arrived"),
                "old_slot_released": Bin.values("old_slot_released"),
            },
            description="[CK-WAIT] 等待中组合候选改选原因：插入更低号槽、他组到达、旧槽释放；采样入口：等待前后候选快照与独立槽模型 (M-WAIT-RESELECT)",
        ),
        CoverPointDef(
            "recover_emit",
            {
                "existing_key_accepted": Bin.values("existing_key_accepted"),
                "new_key_accepted": Bin.values("new_key_accepted"),
            },
            description="[CK-WAIT] 恢复 ready 后既有与新增键均按模型发射且存活集合逐键对账；采样入口：恢复后 walk 握手沿键身份与模型对账 (M-WAIT-RECOVER)",
        ),
    ),
    crosses=(
        CrossDef(
            "occupancy_x_newkey",
            ("occupancy", "new_key_event"),
            include=(
                ("empty", "new_alloc"),
                ("partial", "new_alloc"),
                ("partial", "dup_merge"),
                ("partial", "reselect_lower_slot"),
                ("full", "full_reject"),
            ),
            description="[CK-WAIT] 槽占用×新增键合法交叉：空表新分配、部分占用新分配/重复合并/更低号改选、满分区拒绝；采样入口：提交与等待同沿快照 (COV-WAIT, M-WAIT-FULL, M-WAIT-RESELECT)",
        ),
    ),
    goal=100.0,
    description="COV-WAIT/CK-WAIT 空、满、连续等待与改选边界；对应 FG-CORE / FC-SEND。",
)

COV_FILL_MATCH = CoverGroupDef(
    "cov_fill_match",
    (
        CoverPointDef(
            "response_kind",
            {
                "miss": Bin.values("miss"),
                "single_hit": Bin.values("single_hit"),
                "multi_hit": Bin.values("multi_hit"),
                "fault": Bin.values("fault"),
                "fast_slow_diverge": Bin.values("fast_slow_diverge"),
            },
            description="[CK-FILL] 有效返回后 r+1/r+2 窗口内的未中、单中、多中、故障、快慢分歧五箱；无返回历史不采样；采样入口：PTW 返回监视器与独立匹配集合 (COV-FILL, M-FILL-MISS, M-FILL-HIT-VECTOR, M-FILL-PAYLOAD, M-FASTHINT-SCOPE)",
        ),
        CoverPointDef(
            "resp_mode",
            {
                "mode0": Bin.values(0),
                "mode1": Bin.values(1),
                "mode2": Bin.values(2),
                "mode3": Bin.values(3),
            },
            description="[CK-FILL] 采入返回的翻译模式 0..3；采样入口：返回沿寄存后的模式字段 (COV-FILL 模式×级别, M-FILL-MODE0, M-FILL-MODE2, M-FILL-MODE13)",
        ),
        CoverPointDef(
            "resp_level",
            {
                "level0": Bin.values(0),
                "level1": Bin.values(1),
                "level2": Bin.values(2),
                "level3": Bin.values(3),
            },
            description="[CK-FILL] 采入返回的翻译级别 0..3（模式 3 取两级较小级别参与匹配）；采样入口：返回沿寄存后的级别字段 (COV-FILL 模式×级别, M-FILL-MODE0, M-FILL-MODE2, M-FILL-MODE13, M-FILL-MODE3-LEVEL0)",
        ),
        CoverPointDef(
            "global_perm",
            {
                "global0": Bin.values(0),
                "global1": Bin.values(1),
            },
            description="[CK-FILL] 返回全局位开/关；采样入口：返回沿一级权限全局位字段 (COV-FILL 全局位×标识变化, M-FILL-MODE0, M-FILL-MODE13)",
        ),
        CoverPointDef(
            "ident_change",
            {
                "stable": Bin.values("stable"),
                "changed_live": Bin.values("changed_live"),
            },
            description="[CK-FILL] 槽生命周期内实时 ASID/VMID 标识保持不变或已变化；采样入口：独立槽记录与实时 ctx 快照对比 (COV-FILL 全局位×标识变化, M-FILL-LIVE-CTX)",
        ),
        CoverPointDef(
            "match_path",
            {
                "mode0_hit": Bin.values("mode0_hit"),
                "mode2_hit": Bin.values("mode2_hit"),
                "mode13_hit": Bin.values("mode13_hit"),
                "mode3_level0_short": Bin.values("mode3_level0_short"),
                "mode_mismatch": Bin.values("mode_mismatch"),
                "live_ctx_hit": Bin.values("live_ctx_hit"),
                "unsent_slot_hit": Bin.values("unsent_slot_hit"),
            },
            description="[CK-FILL] 模式 0 一级匹配、模式 2 二级匹配、模式 1/3 匹配、模式 3 零级缩短、模式不等不命中、实时 ctx 命中与未发送占用槽命中；采样入口：独立匹配模型与 r+1 fill 快照 (M-FILL-MODE0, M-FILL-MODE2, M-FILL-MODE13, M-FILL-MODE-MISMATCH, M-FILL-LIVE-CTX, M-FILL-NOSENT)",
        ),
        CoverPointDef(
            "level0_rule",
            {
                "mode0_valididx": Bin.values("mode0_valididx"),
                "mode0_n_shorten": Bin.values("mode0_n_shorten"),
                "mode2_full_page": Bin.values("mode2_full_page"),
                "mode2_n_shorten": Bin.values("mode2_n_shorten"),
                "mode3_two_stage_shorten": Bin.values("mode3_two_stage_shorten"),
                "mode3_full_page": Bin.values("mode3_full_page"),
            },
            description="[CK-FILL] 零级非 N/valididx 与 N 缩短规则、模式 2 零级全页号/N、模式 3 两级级别缩短与全页号；采样入口：返回级别与 N/valididx 字段对独立匹配模型的分支归类 (M-FILL-MODE0, M-FILL-MODE2, M-FILL-MODE3-LEVEL0)",
        ),
    ),
    crosses=(
        CrossDef(
            "mode_x_level",
            ("resp_mode", "resp_level"),
            description="[CK-FILL] 模式×级别合法交叉，覆盖模式 0/1/2/3 与级别 0/1/2/3；采样入口：返回沿寄存字段 (COV-FILL, M-FILL-MODE0, M-FILL-MODE2, M-FILL-MODE13, M-FILL-MODE3-LEVEL0)",
        ),
        CrossDef(
            "global_x_ident_change",
            ("global_perm", "ident_change"),
            description="[CK-FILL] 全局位×标识变化（保持/实时变化）合法交叉；采样入口：返回全局位与独立槽/ctx 变化记录 (COV-FILL, M-FILL-LIVE-CTX)",
        ),
    ),
    goal=100.0,
    description="COV-FILL/CK-FILL 返回匹配侧：模式、级别、上下文、全局位与零级规则；对应 FG-CORE / FC-MATCH。",
)

COV_FILL_BROADCAST = CoverGroupDef(
    "cov_fill_broadcast",
    (
        CoverPointDef(
            "vector_a",
            {
                "zero": Bin.values(0),
                "one": Bin.values(1),
            },
            description="[CK-FILL] r+1 组 A 命中位 vector_0 实测，未命中为 0；采样入口：io_tlb_resp_bits_vector_0 与 io_tlb_resp_valid 快照 (M-FILL-HIT-VECTOR, M-FILL-MISS)",
        ),
        CoverPointDef(
            "vector_b",
            {
                "zero": Bin.values(0),
                "one": Bin.values(1),
            },
            description="[CK-FILL] r+1 组 B 命中位 vector_4 实测，未命中为 0；采样入口：io_tlb_resp_bits_vector_4 与有效位快照 (M-FILL-HIT-VECTOR, M-FILL-MISS)",
        ),
        CoverPointDef(
            "vector_c",
            {
                "zero": Bin.values(0),
                "one": Bin.values(1),
            },
            description="[CK-FILL] r+1 组 C 命中位 vector_6 实测，未命中为 0；采样入口：io_tlb_resp_bits_vector_6 与有效位快照 (M-FILL-HIT-VECTOR, M-FILL-MISS)",
        ),
        CoverPointDef(
            "getgpa_select",
            {
                "single_slot_gpa0": Bin.values("single_slot_gpa0"),
                "single_slot_gpa1": Bin.values("single_slot_gpa1"),
                "multi_slot_lowest_gpa0": Bin.values("multi_slot_lowest_gpa0"),
                "multi_slot_lowest_gpa1": Bin.values("multi_slot_lowest_gpa1"),
                "mixed_slots_lowest_gpa0": Bin.values("mixed_slots_lowest_gpa0"),
                "mixed_slots_lowest_gpa1": Bin.values("mixed_slots_lowest_gpa1"),
            },
            description="[CK-FILL] getGpa_0/4/6 各取本组最低命中槽属性，含同组多命中与混合属性；采样入口：独立命中集合槽属性与 r+1 io_tlb_resp_bits_getGpa_0/4/6 (M-FILL-ATTRIB-GPA)",
        ),
        CoverPointDef(
            "prefetch_select",
            {
                "group_c_covers": Bin.values("group_c_covers"),
                "group_b_covers": Bin.values("group_b_covers"),
                "group_a_covers": Bin.values("group_a_covers"),
                "cb_mixed_c_wins": Bin.values("cb_mixed_c_wins"),
                "ba_mixed_b_wins": Bin.values("ba_mixed_b_wins"),
                "cba_mixed_c_wins": Bin.values("cba_mixed_c_wins"),
            },
            description="[CK-FILL] fromHwPrefetch 按 C、B、A 取首个命中组值且不对多组属性求或；采样入口：独立命中组集合槽属性与 r+1 data_fromHwPrefetch (M-FILL-ATTRIB-PREFETCH)",
        ),
        CoverPointDef(
            "fault_presence",
            {
                "fault0": Bin.values(0),
                "fault1": Bin.values(1),
            },
            description="[CK-FILL] 返回故障位开/关，故障原样透传且不单独取消匹配；采样入口：返回与 r+1 fill 载荷故障字段 (M-FILL-PAYLOAD, COV-FILL)",
        ),
        CoverPointDef(
            "hit_class",
            {
                "miss": Bin.values("miss"),
                "single": Bin.values("single"),
                "multi": Bin.values("multi"),
            },
            description="[CK-FILL] r+1 实测命中槽数归类：未中/单中/多中；采样入口：独立匹配集合与实测组向量核对快照 (M-FILL-HIT-VECTOR, M-FILL-MISS)",
        ),
        CoverPointDef(
            "release_state",
            {
                "single_slot_released": Bin.values("single_slot_released"),
                "multi_slots_released": Bin.values("multi_slots_released"),
                "reallocated_after_release": Bin.values("reallocated_after_release"),
            },
            description="[CK-FILL] 所有命中槽一并释放，此后不再命中并可重新分配；采样入口：后续 walk/fill 观察与独立槽存活集合 (M-FILL-RELEASE)",
        ),
        CoverPointDef(
            "continuous_stream",
            {
                "back_to_back_responses": Bin.values("back_to_back_responses"),
                "response_settled_no_extra": Bin.values("response_settled_no_extra"),
            },
            description="[CK-FILL] 连续有效返回逐拍覆盖采样与回填，观察窗口结束后无额外响应；采样入口：PTW 返回监视器逐拍与静默窗口观察 (M-FILL-CONTINUOUS)",
        ),
    ),
    crosses=(
        CrossDef(
            "group_vector_combo",
            ("vector_a", "vector_b", "vector_c"),
            description="[CK-FILL] 三组组位单热/多热合法组合（含未中）与有效位之或一致；采样入口：r+1 io_tlb_resp_valid 与 vector_0/4/6 同拍快照 (M-FILL-HIT-VECTOR, M-FILL-MISS, COV-FILL)",
        ),
        CrossDef(
            "fault_x_hit",
            ("fault_presence", "hit_class"),
            description="[CK-FILL] 故障位×未中/单中/多中交叉，故障不取消匹配且透传；采样入口：返回故障位与 r+1 命中槽数快照 (M-FILL-PAYLOAD, M-FILL-HIT-VECTOR, COV-FILL)",
        ),
    ),
    goal=100.0,
    description="COV-FILL/CK-FILL 回填广播侧：组位、载荷、组级属性、释放与连续响应；对应 FG-CORE / FC-MATCH。",
)

COV_FILL_HINT = CoverGroupDef(
    "cov_fill_hint",
    (
        CoverPointDef(
            "slow_hint_valid",
            {
                "valid": Bin.values("valid"),
                "invalid": Bin.values("invalid"),
            },
            description="[CK-FILL] r+2 A 普通响应提示有效与编号，有效时必须对应 A 组命中；采样入口：r+2 io_hint_resp_valid/bits_id 与返回窗口快照 (M-HINT-RESP)",
        ),
        CoverPointDef(
            "replay_all",
            {
                "replay0": Bin.values(0),
                "replay1": Bin.values(1),
            },
            description="[CK-FILL] A 组命中数达到至少二时 replay_all=1 否则为 0（仅 A 组范围按 RTL 推断 OB-03）；采样入口：r+2 io_hint_resp_bits_replay_all 与独立 A 组命中计数 (M-HINT-REPLAY)",
        ),
        CoverPointDef(
            "fast_hint_valid",
            {
                "valid_with_match": Bin.values("valid_with_match"),
                "invalid_no_match": Bin.values("invalid_no_match"),
            },
            description="[CK-FILL] r+1 A 快速旁路在采入与输出两拍均无清空且存在匹配时给有效快速编号；采样入口：r+1 io_fastHint_valid/id 与无清空历史快照 (M-FASTHINT-VALID)",
        ),
        CoverPointDef(
            "fast_hint_key_mode",
            {
                "mode2_s2_tag": Bin.values("mode2_s2_tag"),
                "non_mode2_s1_tag_low": Bin.values("non_mode2_s1_tag_low"),
            },
            description="[CK-FILL] 快速提示模式 2 取二级标签、否则一级标签拼低位并比较完整 38 位 VPN 与模式；采样入口：返回模式/标签与 r+1 快速匹配观察 (M-FASTHINT-KEY)",
        ),
        CoverPointDef(
            "fast_slow_relation",
            {
                "fast_only": Bin.values("fast_only"),
                "slow_only": Bin.values("slow_only"),
                "agree_hit": Bin.values("agree_hit"),
                "agree_miss": Bin.values("agree_miss"),
                "fast_suppressed_by_clear": Bin.values("fast_suppressed_by_clear"),
            },
            description="[CK-FILL] 快速与正式回填命中关系：仅快/仅慢/一致命中/一致未中/清空抑制快速但慢速可见；采样入口：r+1 快速提示、r+1 fill 与清空历史联合快照 (M-FASTHINT-SCOPE, COV-FILL 快慢分歧, M-FASTHINT-VALID)",
        ),
        CoverPointDef(
            "fast_hint_scope",
            {
                "a_slot_fast_hit": Bin.values("a_slot_fast_hit"),
                "b_or_c_hit_no_fast_hint": Bin.values("b_or_c_hit_no_fast_hint"),
                "context_mismatch_fast_still_hit": Bin.values("context_mismatch_fast_still_hit"),
            },
            description="[CK-FILL] 仅 A 组存在快速路径，B/C 命中无快速提示；快速提示不检查上下文与大页掩码，快速有效不等价正式回填；采样入口：独立槽所在组/上下文记录与 r+1 快速提示快照 (M-FASTHINT-SCOPE, M-FASTHINT-KEY)",
        ),
    ),
    goal=100.0,
    description="COV-FILL/CK-FILL 提示侧：A 普通提示、replay_all、快速旁路与快慢分歧；对应 FG-CORE / FC-MATCH。",
)

COV_CLEAR_EVENT = CoverGroupDef(
    "cov_clear_event",
    (
        CoverPointDef(
            "clear_source",
            {
                "sfence": Bin.values("sfence"),
                "satp_changed": Bin.values("satp_changed"),
                "vsatp_changed": Bin.values("vsatp_changed"),
                "hgatp_changed": Bin.values("hgatp_changed"),
                "priv_virt_changed": Bin.values("priv_virt_changed"),
                "async_reset": Bin.values("async_reset"),
            },
            description="[CK-CLEAR] 五类 ctx 事件与异步复位清除源；采样入口：事件 t 采样沿控制输入日志与复位沿快照 (COV-CLEAR, M-CLEAR-FIVE, M-RESET-ASYNC)",
        ),
        CoverPointDef(
            "history_class",
            {
                "pending_not_sent": Bin.values("pending_not_sent"),
                "already_sent": Bin.values("already_sent"),
            },
            description="[CK-CLEAR] 取消源生效时存在待发槽或已发槽历史；采样入口：事件/复位沿独立槽存活与 sent 历史快照 (COV-CLEAR 取消源×待发或已发, M-CLEAR-FIVE, M-RESET-ASYNC)",
        ),
        CoverPointDef(
            "clear_pattern",
            {
                "single_event": Bin.values("single_event"),
                "consecutive_events": Bin.values("consecutive_events"),
                "id_only_change": Bin.values("id_only_change"),
                "quiescent_no_clear": Bin.values("quiescent_no_clear"),
            },
            description="[CK-CLEAR] 单次事件、连续事件逐拍延长、仅改变 ASID/VMID 标识不清空、事件全低且延迟链排空后不再清除；采样入口：事件序列逐拍历史与延迟链模型快照 (COV-CLEAR, M-CLEAR-CONT, M-CLEAR-IDONLY)",
        ),
        CoverPointDef(
            "clear_timing_phase",
            {
                "event_t_sample": Bin.values("event_t_sample"),
                "clear_at_t_plus_2": Bin.values("clear_at_t_plus_2"),
                "no_candidate_at_t_plus_3": Bin.values("no_candidate_at_t_plus_3"),
                "window_new_alloc_also_cleared": Bin.values("window_new_alloc_also_cleared"),
            },
            description="[CK-CLEAR] 事件 t 采样、t+2 沿清除（含窗口内新分配）、t+3 无 walk 候选；采样入口：事件后逐拍 walk 候选与独立存活模型快照 (M-CLEAR-FIVE, M-CLEAR-CONT)",
        ),
        CoverPointDef(
            "rr_history",
            {
                "preserved_after_clear": Bin.values("preserved_after_clear"),
                "reset_restores_b_c_a": Bin.values("reset_restores_b_c_a"),
            },
            description="[CK-CLEAR] 清空不重置组间轮询历史；复位恢复首次三组竞争 B、C、A 初值；采样入口：清空/复位后连续握手胜者组序列与独立轮询模型 (M-CLEAR-RRHIST, M-RESET-RR)",
        ),
        CoverPointDef(
            "post_clear",
            {
                "old_slot_no_longer_hits": Bin.values("old_slot_no_longer_hits"),
                "new_key_reallocated": Bin.values("new_key_reallocated"),
                "new_key_issued": Bin.values("new_key_issued"),
            },
            description="[CK-CLEAR] 清空后旧槽不再命中、新键可重新分配并按正常时延发射；采样入口：清空后返回/提交/walk 逐拍快照与独立模型 (M-CLEAR-RESEND)",
        ),
    ),
    crosses=(
        CrossDef(
            "source_x_history",
            ("clear_source", "history_class"),
            description="[CK-CLEAR] 取消源×待发/已发交叉：五类事件与异步复位均各命中待发与已发两类历史 (COV-CLEAR, M-CLEAR-FIVE, M-RESET-ASYNC)",
        ),
    ),
    goal=100.0,
    description="COV-CLEAR/CK-CLEAR 清除侧：五事件与复位源、延迟相位、轮询历史保留与恢复；对应 FG-RECOVERY / FC-CANCEL。",
)

COV_CLEAR_OVERLAP = CoverGroupDef(
    "cov_clear_overlap",
    (
        CoverPointDef(
            "overlap_case",
            {
                "clear_same_edge_as_handshake": Bin.values("clear_same_edge_as_handshake"),
                "clear_same_edge_as_reply_capture": Bin.values("clear_same_edge_as_reply_capture"),
                "accepted_request_not_aborted": Bin.values("accepted_request_not_aborted"),
                "pre_clear_candidate_visible": Bin.values("pre_clear_candidate_visible"),
                "post_clear_candidate_gone": Bin.values("post_clear_candidate_gone"),
            },
            description="[CK-CLEAR] 清空与 walk 握手或 reply 采入同沿、沿前候选可见与沿后旧候选失效、已握手请求不被撤销或内部重发；采样入口：交叠沿前后同拍 walk/fill/提示与独立模型快照 (M-CLEAR-PREPOST, M-CLEAR-SAMEFILL, M-CLEAR-NOABORT)",
        ),
        CoverPointDef(
            "hint_under_clear",
            {
                "fast_hint_suppressed_capture_edge": Bin.values("fast_hint_suppressed_capture_edge"),
                "fast_hint_suppressed_output_edge": Bin.values("fast_hint_suppressed_output_edge"),
            },
            description="[CK-CLEAR] 清空在快速提示采入拍或输出拍抑制 A 快速提示，正式命中仍可见；采样入口：r/r+1 清空历史与 io_fastHint_valid/io_tlb_resp_valid 同拍快照 (M-CLEAR-SAMEFILL, M-FASTHINT-VALID)",
        ),
    ),
    goal=100.0,
    description="CK-CLEAR 交叠侧：清空/复位与握手、返回采入及提示交叠；对应 FG-RECOVERY / FC-CANCEL。",
)

COV_CLEAR_RESET = CoverGroupDef(
    "cov_clear_reset",
    (
        CoverPointDef(
            "reset_state_at_assert",
            {
                "reset_with_pending_slots": Bin.values("reset_with_pending_slots"),
                "reset_with_sent_slots": Bin.values("reset_with_sent_slots"),
                "reset_with_active_fast_match": Bin.values("reset_with_active_fast_match"),
                "reset_with_valid_resp": Bin.values("reset_with_valid_resp"),
                "reset_with_rr_history": Bin.values("reset_with_rr_history"),
            },
            description="[CK-CLEAR] 异步 rst 断言时的待发槽、已发槽、快速匹配有效、返回有效与轮询历史状态；采样入口：rst 断言前后独立状态与端口有效位快照 (M-RESET-ASYNC)",
        ),
        CoverPointDef(
            "post_reset_effect",
            {
                "walk_invalid": Bin.values("walk_invalid"),
                "fill_invalid": Bin.values("fill_invalid"),
                "fast_hint_invalid": Bin.values("fast_hint_invalid"),
                "new_key_recover_alloc": Bin.values("new_key_recover_alloc"),
                "new_key_recover_handshake": Bin.values("new_key_recover_handshake"),
                "new_key_recover_fill": Bin.values("new_key_recover_fill"),
            },
            description="[CK-CLEAR] 复位后 walk/fill/快速提示无效；释放并排空延迟链后新键可分配、发射与回填；采样入口：复位后及恢复事务逐拍端口快照与独立模型 (M-RESET-ASYNC, M-RESET-RECOVER)",
        ),
        CoverPointDef(
            "reset_quiet",
            {
                "quiet_hold_events_low": Bin.values("quiet_hold_events_low"),
                "two_clean_rising_edges": Bin.values("two_clean_rising_edges"),
                "delay_chain_drained": Bin.values("delay_chain_drained"),
            },
            description="[CK-CLEAR] 复位期间 ctx 事件与业务置低并给至少两个干净上升沿；载荷/普通提示寄存/延迟链无异步清零保证不比较零值，延迟链排空后再提交；采样入口：复位窗口监视器与延迟链模型快照 (M-RESET-QUIET, M-RESET-NOZERO)",
        ),
    ),
    goal=100.0,
    description="CK-CLEAR 复位侧：异步复位清除、恢复与静默前提；对应 FG-RECOVERY / FC-CANCEL。",
)

FORMAL_GROUPS = {
    "cov_in_submit": COV_IN_SUBMIT,
    "cov_env_reset": COV_ENV_RESET,
    "cov_env_legal": COV_ENV_LEGAL,
    "cov_send_alloc": COV_SEND_ALLOC,
    "cov_send_issue": COV_SEND_ISSUE,
    "cov_wait": COV_WAIT,
    "cov_fill_match": COV_FILL_MATCH,
    "cov_fill_broadcast": COV_FILL_BROADCAST,
    "cov_fill_hint": COV_FILL_HINT,
    "cov_clear_event": COV_CLEAR_EVENT,
    "cov_clear_overlap": COV_CLEAR_OVERLAP,
    "cov_clear_reset": COV_CLEAR_RESET,
}

GROUP_TRACEABILITY = {
    "cov_in_submit": {
        "fg": "FG-API",
        "fc": "FC-INPUT",
        "ck": "CK-ENV",
        "cov": "COV-IN",
        "scenarios": ("SC-ENV-DOMAIN", "SC-SEND-ALLOC"),
        "planned_units": ("M-ENV-LEGAL",),
        "sampling_entry": "PTWFilterCoverage.sample_in_submit",
        "sample_phase": "每个合法有效提交沿（逐路）从输入日志快照采样；复位期提交不采样",
    },
    "cov_env_reset": {
        "fg": "FG-API",
        "fc": "FC-INPUT",
        "ck": "CK-ENV",
        "cov": "COV-IN",
        "scenarios": ("SC-ENV-DOMAIN", "SC-CLEAR-RESET"),
        "planned_units": ("M-ENV-RESET", "M-RESET-QUIET"),
        "sampling_entry": "PTWFilterCoverage.sample_env_reset",
        "sample_phase": "复位静默窗口与释放沿，输入监视器记录静默与至少两个干净上升沿",
    },
    "cov_env_legal": {
        "fg": "FG-API",
        "fc": "FC-INPUT",
        "ck": "CK-ENV",
        "cov": "COV-IN",
        "scenarios": ("SC-ENV-DOMAIN",),
        "planned_units": ("M-ENV-LEGAL", "M-ENV-NOHITPRECOND"),
        "sampling_entry": "PTWFilterCoverage.sample_env_legal",
        "sample_phase": "每类合法输入有效沿的输入日志检查，同时记录此前是否已有输出命中",
    },
    "cov_send_alloc": {
        "fg": "FG-CORE",
        "fc": "FC-SEND",
        "ck": "CK-SEND",
        "cov": "COV-SEND/COV-IN",
        "scenarios": ("SC-SEND-ALLOC", "SC-SEND-ARB"),
        "planned_units": (
            "M-SEND-DEDUP-SAME", "M-SEND-DEDUP-CROSS", "M-SEND-RETOVERLAP",
            "M-SEND-SLOTMAP", "M-SEND-PARALLEL", "M-SEND-PROPS",
            "M-HINT-REQ-ID", "M-HINT-REQ-FULL", "M-HINT-REQ-OTHERS",
        ),
        "sampling_entry": "PTWFilterCoverage.sample_send_alloc",
        "sample_phase": "合法提交沿先按独立分区记分板归类分配结果，再在提交后一拍对齐 A 前三路 hint_req",
    },
    "cov_send_issue": {
        "fg": "FG-CORE",
        "fc": "FC-SEND",
        "ck": "CK-SEND",
        "cov": "COV-SEND",
        "scenarios": ("SC-SEND-ARB",),
        "planned_units": (
            "M-SEND-GROUP-LOWEST", "M-SEND-RR-ORDER",
            "M-SEND-HANDSHAKE", "M-SEND-OCCUPY",
        ),
        "sampling_entry": "PTWFilterCoverage.sample_send_issue",
        "sample_phase": "io_ptw_req_0_valid && ready 握手沿；未接受拍不采样，但等待快照由 cov_wait 统计",
    },
    "cov_wait": {
        "fg": "FG-CORE",
        "fc": "FC-SEND",
        "ck": "CK-WAIT",
        "cov": "COV-WAIT",
        "scenarios": ("SC-SEND-WAIT",),
        "planned_units": (
            "M-WAIT-EMPTY", "M-WAIT-FULL", "M-WAIT-BACKPRESSURE",
            "M-WAIT-RESELECT", "M-WAIT-RECOVER",
        ),
        "sampling_entry": "PTWFilterCoverage.sample_wait",
        "sample_phase": "每个空拍、满分区提交沿、valid&&!ready 等待拍、候选改选沿与恢复握手沿",
    },
    "cov_fill_match": {
        "fg": "FG-CORE",
        "fc": "FC-MATCH",
        "ck": "CK-FILL",
        "cov": "COV-FILL",
        "scenarios": ("SC-FILL-MATCH",),
        "planned_units": (
            "M-FILL-MODE0", "M-FILL-MODE2", "M-FILL-MODE13",
            "M-FILL-MODE3-LEVEL0", "M-FILL-MODE-MISMATCH",
            "M-FILL-LIVE-CTX", "M-FILL-NOSENT",
        ),
        "sampling_entry": "PTWFilterCoverage.sample_fill_match",
        "sample_phase": "有效返回采入后 r+1 窗口，以独立匹配集合与返回寄存字段同拍归类；无返回历史不采样",
    },
    "cov_fill_broadcast": {
        "fg": "FG-CORE",
        "fc": "FC-MATCH",
        "ck": "CK-FILL",
        "cov": "COV-FILL",
        "scenarios": ("SC-FILL-BROADCAST",),
        "planned_units": (
            "M-FILL-HIT-VECTOR", "M-FILL-PAYLOAD", "M-FILL-ATTRIB-GPA",
            "M-FILL-ATTRIB-PREFETCH", "M-FILL-MISS", "M-FILL-RELEASE",
            "M-FILL-CONTINUOUS",
        ),
        "sampling_entry": "PTWFilterCoverage.sample_fill_broadcast",
        "sample_phase": "有效返回 r+1 填回填广播同拍快照，以及窗口结束后静默沿；未命中组 GPA/无效载荷不比较数值",
    },
    "cov_fill_hint": {
        "fg": "FG-CORE",
        "fc": "FC-MATCH",
        "ck": "CK-FILL",
        "cov": "COV-FILL",
        "scenarios": ("SC-FILL-HINT",),
        "planned_units": (
            "M-HINT-RESP", "M-HINT-REPLAY", "M-FASTHINT-VALID",
            "M-FASTHINT-KEY", "M-FASTHINT-SCOPE",
        ),
        "sampling_entry": "PTWFilterCoverage.sample_fill_hint",
        "sample_phase": "r+1 快速提示与正式回填联合快照缓存后，在 r+2 普通提示有效沿一并采样；多命中推断排序不设 formal bin",
    },
    "cov_clear_event": {
        "fg": "FG-RECOVERY",
        "fc": "FC-CANCEL",
        "ck": "CK-CLEAR",
        "cov": "COV-CLEAR",
        "scenarios": ("SC-CLEAR-EVENT",),
        "planned_units": (
            "M-CLEAR-FIVE", "M-CLEAR-CONT", "M-CLEAR-IDONLY",
            "M-CLEAR-RRHIST", "M-CLEAR-RESEND",
        ),
        "sampling_entry": "PTWFilterCoverage.sample_clear_event_source / sample_clear_event_effect",
        "sample_phase": "事件 t 采样沿按源与待发/已发历史采样；延迟清除窗口 t+2/t+3、连续事件、仅改标识、轮询保留与恢复后事务逐拍采样",
    },
    "cov_clear_overlap": {
        "fg": "FG-RECOVERY",
        "fc": "FC-CANCEL",
        "ck": "CK-CLEAR",
        "cov": "COV-CLEAR",
        "scenarios": ("SC-CLEAR-OVERLAP",),
        "planned_units": ("M-CLEAR-PREPOST", "M-CLEAR-SAMEFILL", "M-CLEAR-NOABORT"),
        "sampling_entry": "PTWFilterCoverage.sample_clear_overlap",
        "sample_phase": "清空与 walk 握手或 reply 采入同沿及其前后拍；清空抑制快速提示的采入/输出拍",
    },
    "cov_clear_reset": {
        "fg": "FG-RECOVERY",
        "fc": "FC-CANCEL",
        "ck": "CK-CLEAR",
        "cov": "COV-CLEAR",
        "scenarios": ("SC-CLEAR-RESET",),
        "planned_units": (
            "M-RESET-ASYNC", "M-RESET-RR", "M-RESET-RECOVER",
            "M-RESET-NOZERO", "M-RESET-QUIET",
        ),
        "sampling_entry": "PTWFilterCoverage.sample_clear_reset",
        "sample_phase": "rst 异步断言沿前状态、复位后 walk/fill/fastHint 无效观察、释放排空后的新键恢复事务，以及复位静默窗口监视",
    },
}

DEFERRED_COVERAGE = {
    "M-FILL-HINT-ORDER": "gap: OB-03/OB-04 多命中提示编号排序与 replay_all 跨组范围仅由 RTL 推断，无独立 oracle，不设 formal bin",
    "M-LINK-PEER": "gap: OPEN-LINK 缺少对端重试、无损交接与等待约束的独立判据",
    "M-EPOCH-STALE": "gap: OPEN-EPOCH 缺少系统排空契约与跨代隔离独立判据",
}


class PTWFilterCoverage:
    """Formal functional coverage groups with transactional sampling helpers.

    The environment/monitor stage must call the matching helper for every
    qualified observation (see GROUP_TRACEABILITY[*]['sample_phase']). The same
    coverage instance is kept for one run; helpers do not advance or drive the
    DUT and do not replace scoreboard/assertion checks.
    """

    def __init__(self, run_metadata=None):
        self.cov_in_submit = COV_IN_SUBMIT.instantiate(
            "PTWFilter_1.cov_in_submit", run_metadata=run_metadata, capture=True
        )
        self.cov_env_reset = COV_ENV_RESET.instantiate(
            "PTWFilter_1.cov_env_reset", run_metadata=run_metadata, capture=True
        )
        self.cov_env_legal = COV_ENV_LEGAL.instantiate(
            "PTWFilter_1.cov_env_legal", run_metadata=run_metadata, capture=True
        )
        self.cov_send_alloc = COV_SEND_ALLOC.instantiate(
            "PTWFilter_1.cov_send_alloc", run_metadata=run_metadata, capture=True
        )
        self.cov_send_issue = COV_SEND_ISSUE.instantiate(
            "PTWFilter_1.cov_send_issue", run_metadata=run_metadata, capture=True
        )
        self.cov_wait = COV_WAIT.instantiate(
            "PTWFilter_1.cov_wait", run_metadata=run_metadata, capture=True
        )
        self.cov_fill_match = COV_FILL_MATCH.instantiate(
            "PTWFilter_1.cov_fill_match", run_metadata=run_metadata, capture=True
        )
        self.cov_fill_broadcast = COV_FILL_BROADCAST.instantiate(
            "PTWFilter_1.cov_fill_broadcast", run_metadata=run_metadata, capture=True
        )
        self.cov_fill_hint = COV_FILL_HINT.instantiate(
            "PTWFilter_1.cov_fill_hint", run_metadata=run_metadata, capture=True
        )
        self.cov_clear_event = COV_CLEAR_EVENT.instantiate(
            "PTWFilter_1.cov_clear_event", run_metadata=run_metadata, capture=True
        )
        self.cov_clear_overlap = COV_CLEAR_OVERLAP.instantiate(
            "PTWFilter_1.cov_clear_overlap", run_metadata=run_metadata, capture=True
        )
        self.cov_clear_reset = COV_CLEAR_RESET.instantiate(
            "PTWFilter_1.cov_clear_reset", run_metadata=run_metadata, capture=True
        )
        self.groups = {
            "cov_in_submit": self.cov_in_submit,
            "cov_env_reset": self.cov_env_reset,
            "cov_env_legal": self.cov_env_legal,
            "cov_send_alloc": self.cov_send_alloc,
            "cov_send_issue": self.cov_send_issue,
            "cov_wait": self.cov_wait,
            "cov_fill_match": self.cov_fill_match,
            "cov_fill_broadcast": self.cov_fill_broadcast,
            "cov_fill_hint": self.cov_fill_hint,
            "cov_clear_event": self.cov_clear_event,
            "cov_clear_overlap": self.cov_clear_overlap,
            "cov_clear_reset": self.cov_clear_reset,
        }

    def sample_in_submit(self, submit_lane, submit_mode):
        self.cov_in_submit.sample(
            {"submit_lane": submit_lane, "submit_mode": submit_mode},
            details=False,
        )

    def sample_env_reset(self, reset_window):
        self.cov_env_reset.sample(
            {"reset_window": reset_window},
            details=False,
        )

    def sample_env_legal(
        self,
        legal_input_class,
        prior_hit_state=_NOT_APPLICABLE,
    ):
        self.cov_env_legal.sample(
            {
                "legal_input_class": legal_input_class,
                "prior_hit_state": prior_hit_state,
            },
            details=False,
        )

    def sample_send_alloc(
        self,
        alloc_partition=_NOT_APPLICABLE,
        alloc_result=_NOT_APPLICABLE,
        slot_number=-1,
        get_gpa=-1,
        from_hw_prefetch=-1,
        hint_req_outcome=_NOT_APPLICABLE,
        hint_req_lane=_NOT_APPLICABLE,
    ):
        self.cov_send_alloc.sample(
            {
                "alloc_partition": alloc_partition,
                "alloc_result": alloc_result,
                "slot_number": slot_number,
                "get_gpa": get_gpa,
                "from_hw_prefetch": from_hw_prefetch,
                "hint_req_outcome": hint_req_outcome,
                "hint_req_lane": hint_req_lane,
            },
            details=False,
        )

    def sample_send_issue(
        self,
        winner_group=_NOT_APPLICABLE,
        contention=_NOT_APPLICABLE,
        intra_group_order=_NOT_APPLICABLE,
        rr_order=_NOT_APPLICABLE,
        handshake_accept="accepted",
    ):
        self.cov_send_issue.sample(
            {
                "winner_group": winner_group,
                "contention": contention,
                "intra_group_order": intra_group_order,
                "rr_order": rr_order,
                "handshake_accept": handshake_accept,
            },
            details=False,
        )

    def sample_wait(
        self,
        wait_kind=_NOT_APPLICABLE,
        occupancy=_NOT_APPLICABLE,
        new_key_event=_NOT_APPLICABLE,
        backpressure=_NOT_APPLICABLE,
        reselect_cause=_NOT_APPLICABLE,
        recover_emit=_NOT_APPLICABLE,
    ):
        self.cov_wait.sample(
            {
                "wait_kind": wait_kind,
                "occupancy": occupancy,
                "new_key_event": new_key_event,
                "backpressure": backpressure,
                "reselect_cause": reselect_cause,
                "recover_emit": recover_emit,
            },
            details=False,
        )

    def sample_fill_match(
        self,
        response_kind=_NOT_APPLICABLE,
        resp_mode=-1,
        resp_level=-1,
        global_perm=-1,
        ident_change=_NOT_APPLICABLE,
        match_path=_NOT_APPLICABLE,
        level0_rule=_NOT_APPLICABLE,
    ):
        self.cov_fill_match.sample(
            {
                "response_kind": response_kind,
                "resp_mode": resp_mode,
                "resp_level": resp_level,
                "global_perm": global_perm,
                "ident_change": ident_change,
                "match_path": match_path,
                "level0_rule": level0_rule,
            },
            details=False,
        )

    def sample_fill_broadcast(
        self,
        vector_a=-1,
        vector_b=-1,
        vector_c=-1,
        getgpa_select=_NOT_APPLICABLE,
        prefetch_select=_NOT_APPLICABLE,
        fault_presence=-1,
        hit_class=_NOT_APPLICABLE,
        release_state=_NOT_APPLICABLE,
        continuous_stream=_NOT_APPLICABLE,
    ):
        self.cov_fill_broadcast.sample(
            {
                "vector_a": vector_a,
                "vector_b": vector_b,
                "vector_c": vector_c,
                "getgpa_select": getgpa_select,
                "prefetch_select": prefetch_select,
                "fault_presence": fault_presence,
                "hit_class": hit_class,
                "release_state": release_state,
                "continuous_stream": continuous_stream,
            },
            details=False,
        )

    def sample_fill_hint(
        self,
        slow_hint_valid=_NOT_APPLICABLE,
        replay_all=-1,
        fast_hint_valid=_NOT_APPLICABLE,
        fast_hint_key_mode=_NOT_APPLICABLE,
        fast_slow_relation=_NOT_APPLICABLE,
        fast_hint_scope=_NOT_APPLICABLE,
    ):
        self.cov_fill_hint.sample(
            {
                "slow_hint_valid": slow_hint_valid,
                "replay_all": replay_all,
                "fast_hint_valid": fast_hint_valid,
                "fast_hint_key_mode": fast_hint_key_mode,
                "fast_slow_relation": fast_slow_relation,
                "fast_hint_scope": fast_hint_scope,
            },
            details=False,
        )

    def sample_clear_event_source(self, clear_source, history_classes):
        for history in history_classes:
            self.cov_clear_event.sample(
                {
                    "clear_source": clear_source,
                    "history_class": history,
                    "clear_pattern": _NOT_APPLICABLE,
                    "clear_timing_phase": _NOT_APPLICABLE,
                    "rr_history": _NOT_APPLICABLE,
                    "post_clear": _NOT_APPLICABLE,
                },
                details=False,
            )

    def sample_clear_event_effect(
        self,
        clear_pattern=_NOT_APPLICABLE,
        clear_timing_phase=_NOT_APPLICABLE,
        rr_history=_NOT_APPLICABLE,
        post_clear=_NOT_APPLICABLE,
    ):
        self.cov_clear_event.sample(
            {
                "clear_source": _NOT_APPLICABLE,
                "history_class": _NOT_APPLICABLE,
                "clear_pattern": clear_pattern,
                "clear_timing_phase": clear_timing_phase,
                "rr_history": rr_history,
                "post_clear": post_clear,
            },
            details=False,
        )

    def sample_clear_overlap(
        self,
        overlap_case=_NOT_APPLICABLE,
        hint_under_clear=_NOT_APPLICABLE,
    ):
        self.cov_clear_overlap.sample(
            {
                "overlap_case": overlap_case,
                "hint_under_clear": hint_under_clear,
            },
            details=False,
        )

    def sample_clear_reset(
        self,
        reset_state_at_assert=_NOT_APPLICABLE,
        post_reset_effect=_NOT_APPLICABLE,
        reset_quiet=_NOT_APPLICABLE,
    ):
        self.cov_clear_reset.sample(
            {
                "reset_state_at_assert": reset_state_at_assert,
                "post_reset_effect": post_reset_effect,
                "reset_quiet": reset_quiet,
            },
            details=False,
        )

    def report(self):
        """Return the per-group coverage report for local review."""
        return {name: group.report() for name, group in self.groups.items()}

    def uncovered(self):
        """Return the per-group uncovered point/cross bin paths."""
        return {name: group.uncovered() for name, group in self.groups.items()}


def create_coverage(run_metadata=None):
    """Create one run-scoped collection of the formal coverage groups."""
    return PTWFilterCoverage(run_metadata=run_metadata)
