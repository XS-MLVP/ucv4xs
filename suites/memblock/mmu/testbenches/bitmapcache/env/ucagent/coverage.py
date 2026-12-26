"""Functional coverage model for the BitmapCache DUT.

Every formal cover group maps to one FG/REQ/CK in
docs/spec/design/BitmapCache.md and docs/spec/verification/BitmapCache.md.
The CK association is declared at the start of each point or cross
description.  OPEN-ENV (CK-CANCEL-ENV) and OPEN-BIST (CK-TEST-ENV) have no
confirmed independent oracle and are intentionally not modeled as formal bins.

Sampling is transaction-level: the monitor/scoreboard captures a real DUT
snapshot at the documented observation edge and calls
BitmapCacheCoverage.sample(group_key, fields).  Signal names used to derive
the fields are listed in each group description; no model reads DUT internals.
"""

from toffee import Bin, CoverGroupDef, CoverPointDef, CrossDef, Iff

IF_CLOCK_RESET = CoverGroupDef(
    "if.clock_reset",
    (
        CoverPointDef(
            "clock_phase",
            {
                "main_rising_sample": Bin.values(0),
                "low_phase_gate_latch": Bin.values(1),
            },
            description="[CK-IF-CLOCK-RESET] 主上升沿采样与主时钟低相门控锁存相位",
        ),
        CoverPointDef(
            "gate_source_mask",
            {
                "normal_read": Bin.values(1),
                "fill": Bin.values(2),
                "test_req": Bin.values(4),
                "cg_bore_cgen": Bin.values(8),
                "fill_test": Bin.values(6),
                "fill_cgen": Bin.values(10),
                "test_cgen": Bin.values(12),
                "fill_test_cgen": Bin.values(14),
            },
            description=(
                "[CK-IF-CLOCK-RESET, CK-TEST-GATE] 低相锁存正常读/填充/当前测试请求/"
                "cg_bore_cgen 四源之或的组合"
            ),
        ),
        CoverPointDef(
            "dft_control",
            {
                "hold_masks_write": Bin.values(0),
                "hold_allows_read": Bin.values(1),
                "bypass_inert": Bin.values(2),
                "bp_clken_inert": Bin.values(3),
                "aux_clk_inert": Bin.values(4),
                "aux_ckbp_inert": Bin.values(5),
                "mcp_hold_inert": Bin.values(6),
                "local_cgen_inert": Bin.values(7),
            },
            description=(
                "[CK-IF-CLOCK-RESET, CK-TEST-GATE] 仅 hold 与 cg_bore_cgen 具功能效果，"
                "其余 DFT 控制位不改变数据或时钟"
            ),
        ),
    ),
    goal=100.0,
    description=(
        "FG-IF / REQ-IF-CLOCK-RESET / CK-IF-CLOCK-RESET: 观察 clock/reset、"
        "cg_bore_cgen、sigFromSrams_bore_*_hold/bypass/bp_clken/aux_clk/aux_ckbp/"
        "mcp_hold/cgen 与 boreChildrenBd_bore_req，在主上升沿与低相门控窗口采样。"
    ),
)

LOOKUP_HANDSHAKE = CoverGroupDef(
    "lookup.handshake",
    (
        CoverPointDef(
            "ready_inputs",
            {
                "no_block_000": Bin.values(0),
                "resp_valid_ready_001": Bin.values(1),
                "resp_blocked_010": Bin.values(2),
                "resp_valid_ready_011": Bin.values(3),
                "fill_100": Bin.values(4),
                "fill_resp_ready_101": Bin.values(5),
                "fill_resp_blocked_110": Bin.values(6),
                "fill_resp_valid_ready_111": Bin.values(7),
            },
            description=(
                "[CK-LOOKUP-HANDSHAKE] 四种阻塞组合对应的 "
                "(io_refill_valid, io_resp_valid, io_resp_ready) 编码"
            ),
        ),
        CoverPointDef(
            "accept_handshake",
            {
                "idle_00": Bin.values(0),
                "ready_no_valid_01": Bin.values(1),
                "valid_blocked_10": Bin.values(2),
                "accepted_11": Bin.values(3),
            },
            description="[CK-LOOKUP-HANDSHAKE] io_req_valid/io_req_ready 握手沿接受与阻塞",
        ),
        CoverPointDef(
            "post_accept_change",
            {
                "tag_kept": Bin.values(0),
                "tag_changed_after_accept": Bin.values(1),
            },
            description="[CK-LOOKUP-HANDSHAKE] 接受沿后改变 io_req_bits_tag 不重定向已接受查询",
        ),
        CoverPointDef(
            "takeover_ready",
            {
                "normal": Bin.values(0),
                "test_takeover": Bin.values(1),
            },
            description="[CK-LOOKUP-HANDSHAKE] 测试接管不反馈到 io_req_ready",
        ),
    ),
    goal=100.0,
    description=(
        "FG-LOOKUP / REQ-LOOKUP-HANDSHAKE / CK-LOOKUP-HANDSHAKE: 观察每个主上升沿的 "
        "io_req_valid/io_req_ready、io_refill_valid、io_resp_valid/io_resp_ready 与 "
        "io_req_bits_order/tag，由独立布尔式分类 ready_inputs/accept_handshake。"
    ),
)

LOOKUP_MATCH = CoverGroupDef(
    "lookup.match",
    (
        CoverPointDef(
            "outcome",
            {
                "miss": Bin.values(0),
                "single_hit": Bin.values(1),
                "multi_hit": Bin.values(2),
            },
            description="[CK-LOOKUP-MATCH] 消费沿回复结果域：失配/单命中/多命中",
        ),
        CoverPointDef(
            "hit_way",
            {
                "way0": Bin.values(0),
                "way1": Bin.values(1),
                "way2": Bin.values(2),
                "way3": Bin.values(3),
                "none": Bin.values(4),
            },
            description="[CK-LOOKUP-MATCH] 单命中或最低优先命中路；失配记 none",
        ),
        CoverPointDef(
            "miss_class",
            {
                "no_valid_way": Bin.values(0),
                "valid_way_tag_mismatch": Bin.values(1),
            },
            description="[CK-LOOKUP-MATCH] 失配原因：快照无效位图或有效路标签不匹配",
        ),
        CoverPointDef(
            "miss_reply_shape",
            {
                "hit0_order_preserved_way3_data": Bin.values(0),
            },
            description="[CK-LOOKUP-MATCH] 全失配 hit=0、回送原 order、cfs 取路 3 数据",
        ),
    ),
    goal=100.0,
    description=(
        "FG-LOOKUP / REQ-LOOKUP-MATCH / CK-LOOKUP-MATCH: 在 io_resp_valid && "
        "io_resp_ready 消费沿观察 io_resp_bits_hit、io_resp_bits_cfs_0..7、"
        "io_resp_bits_order，与独立参考表按有效位和 25 位标签匹配预测比较。"
    ),
)

LOOKUP_BYTESEL = CoverGroupDef(
    "lookup.bytesel",
    (
        CoverPointDef(
            "hit_way",
            {
                "way0": Bin.values(0),
                "way1": Bin.values(1),
                "way2": Bin.values(2),
                "way3": Bin.values(3),
            },
            description="[CK-LOOKUP-MATCH, CK-LOOKUP-BYTESEL] 命中路×字节交叉的选路维度",
        ),
        CoverPointDef(
            "byte_sel",
            {
                "b0": Bin.values(0),
                "b1": Bin.values(1),
                "b2": Bin.values(2),
                "b3": Bin.values(3),
                "b4": Bin.values(4),
                "b5": Bin.values(5),
                "b6": Bin.values(6),
                "b7": Bin.values(7),
            },
            description="[CK-LOOKUP-BYTESEL] tag[5:3] 选中的字节索引 0..7",
        ),
        CoverPointDef(
            "tag2_0",
            {
                "t0": Bin.values(0),
                "t1": Bin.values(1),
                "t2": Bin.values(2),
                "t3": Bin.values(3),
                "t4": Bin.values(4),
                "t5": Bin.values(5),
                "t6": Bin.values(6),
                "t7": Bin.values(7),
            },
            description="[CK-LOOKUP-BYTESEL] tag[2:0] 变化不改变 cfs 输出",
        ),
        CoverPointDef(
            "bitmap_pattern",
            {
                "all_zero": Bin.values(0),
                "all_ones": Bin.values(1),
                "distinct_bytes": Bin.values(2),
                "single_bit": Bin.values(3),
            },
            description="[CK-LOOKUP-BYTESEL] 已知位图各位模式下的字节选择",
        ),
    ),
    (
        CrossDef(
            "hit_way_x_byte",
            ("hit_way", "byte_sel"),
            description="[CK-LOOKUP-MATCH, CK-LOOKUP-BYTESEL] 命中路 × 字节 0 至 7（COV-READ）",
        ),
    ),
    goal=100.0,
    description=(
        "FG-LOOKUP / REQ-LOOKUP-BYTESEL / CK-LOOKUP-BYTESEL: 仅在命中回复的消费沿采样，"
        "观察 io_resp_bits_cfs_0..7 与 io_req_bits_tag[5:3]/tag[2:0] 及已写入位图。"
    ),
)

LOOKUP_PIPELINE = CoverGroupDef(
    "lookup.pipeline",
    (
        CoverPointDef(
            "inflight_depth",
            {
                "d0": Bin.values(0),
                "d1": Bin.values(1),
                "d2": Bin.values(2),
            },
            description="[CK-LOOKUP-PIPELINE] 未消费在途查询深度 0/1/2",
        ),
        CoverPointDef(
            "backpressure",
            {
                "none": Bin.values(0),
                "single_cycle": Bin.values(1),
                "multi_cycle": Bin.values(2),
            },
            description="[CK-LOOKUP-PIPELINE] io_resp_valid=1 且 io_resp_ready=0 的背压拍数",
        ),
        CoverPointDef(
            "pipeline_case",
            {
                "back_to_back_every_cycle": Bin.values(0),
                "resp_hold_valid_payload": Bin.values(1),
                "fill_blocks_new_read": Bin.values(2),
                "fill_allows_existing_handover": Bin.values(3),
                "saved_read_restored": Bin.values(4),
                "bypass_does_not_forward_fill": Bin.values(5),
                "recovery_replaces_response": Bin.values(6),
            },
            description=(
                "[CK-LOOKUP-PIPELINE] 连续每拍一笔、背压保持有效载荷、填充阻止新读/允许移交、"
                "保存读值恢复、旁路不转发填充数据与恢复同步替换"
            ),
        ),
        CoverPointDef(
            "latency_order",
            {
                "earliest_n_plus_1_valid_n_plus_2_consume": Bin.values(0),
                "bounded_fill_or_backpressure_window": Bin.values(1),
                "in_accept_order": Bin.values(2),
            },
            description="[CK-LOOKUP-PIPELINE] 沿关系、允许窗口与按接受顺序回复",
        ),
    ),
    goal=100.0,
    description=(
        "FG-LOOKUP / REQ-LOOKUP-PIPELINE / CK-LOOKUP-PIPELINE: 逐拍记录 "
        "io_req_valid/ready 与 io_resp_valid/ready 轨迹及载荷，由独立流水模型在"
        "响应有效沿比较沿关系、顺序、深度、背压保持与保存值恢复。"
    ),
)

LOOKUP_MULTIHIT = CoverGroupDef(
    "lookup.multihit",
    (
        CoverPointDef(
            "dup_alloc_ways",
            {
                "two_ways": Bin.values(2),
                "three_ways": Bin.values(3),
                "four_ways": Bin.values(4),
            },
            description="[CK-LOOKUP-MULTIHIT] 同组连续填充同标签形成多路有效重复项（不查重）",
        ),
        CoverPointDef(
            "priority_winner",
            {
                "way0_over_higher": Bin.values(0),
                "way1_over_higher": Bin.values(1),
                "way2_over_higher": Bin.values(2),
            },
            description="[CK-LOOKUP-MULTIHIT] 多命中返回路 0→3 中首个命中路字节",
        ),
    ),
    goal=100.0,
    description=(
        "FG-LOOKUP / REQ-LOOKUP-MULTIHIT / CK-LOOKUP-MULTIHIT: 通过后续查询或驱逐确认"
        "重复分配成立后，在消费沿观察 io_resp_bits_hit 与 io_resp_bits_cfs_0..7，"
        "与独立参考模型比较首个命中路字节。"
    ),
)

FILL_ALLOC = CoverGroupDef(
    "fill.alloc",
    (
        CoverPointDef(
            "group_state",
            {
                "empty": Bin.values(0),
                "partial": Bin.values(1),
                "full": Bin.values(2),
            },
            description="[CK-FILL-ALLOC] 目标组填充前占用状态：空组/部分占用/全满",
        ),
        CoverPointDef(
            "alloc_way",
            {
                "way0": Bin.values(0),
                "way1": Bin.values(1),
                "way2": Bin.values(2),
                "way3": Bin.values(3),
            },
            description="[CK-FILL-ALLOC] 实际写入路：低路优先或满组树选牺牲路",
        ),
        CoverPointDef(
            "mask_kind",
            {
                "zero_mask": Bin.values(0),
                "one_hot_mask": Bin.values(1),
            },
            description="[CK-FILL-ALLOC] 独热掩码写与零掩码不改存储",
        ),
        CoverPointDef(
            "onehot_index",
            {
                "way0": Bin.values(0),
                "way1": Bin.values(1),
                "way2": Bin.values(2),
                "way3": Bin.values(3),
            },
            description="[CK-FILL-ALLOC] 独热掩码对应路索引",
        ),
        CoverPointDef(
            "bcv_effect",
            {
                "bcv_set": Bin.values(0),
                "others_preserved": Bin.values(1),
            },
            description="[CK-FILL-ALLOC] 置 bcv[组*4+路]=1 且其余 bcv 位保持",
        ),
        CoverPointDef(
            "group_relation",
            {
                "target_group": Bin.values(0),
                "adjacent_group": Bin.values(1),
            },
            description="[CK-FILL-ALLOC] 按实时 io_refill_bits_tag[10:6] 选组（目标组与相邻异组）",
        ),
    ),
    goal=100.0,
    description=(
        "FG-FILL / REQ-FILL-ALLOC / CK-FILL-ALLOC: 观察 io_refill_valid 沿的 "
        "io_refill_bits_tag/data，通过后续查询消费沿、bist 门控读回与驱逐探测"
        "对照独立参考表核对写入路、标签、位图、bcv 与零掩码效果。"
    ),
)

FILL_TREE = CoverGroupDef(
    "fill.tree",
    (
        CoverPointDef(
            "victim_way",
            {
                "way0": Bin.values(0),
                "way1": Bin.values(1),
                "way2": Bin.values(2),
                "way3": Bin.values(3),
            },
            description="[CK-FILL-TREE] 满组连续填充的四种牺牲路均出现",
        ),
        CoverPointDef(
            "tree_root_select",
            {
                "low_pair": Bin.values(0),
                "high_pair": Bin.values(1),
            },
            description="[CK-FILL-TREE] 三位替换树位 2 选路对",
        ),
        CoverPointDef(
            "tree_leaf_select",
            {
                "bit0_in_low_pair": Bin.values(0),
                "bit1_in_high_pair": Bin.values(1),
            },
            description="[CK-FILL-TREE] 低对用位 0、高对用位 1 选对内路",
        ),
        CoverPointDef(
            "tree_update",
            {
                "root_flipped": Bin.values(0),
                "current_pair_flipped": Bin.values(1),
                "other_pair_kept": Bin.values(2),
            },
            description="[CK-FILL-TREE] 更新翻转根与当前对子位并保持另一子位不变",
        ),
        CoverPointDef(
            "same_edge_priority",
            {
                "fill_over_hit_update": Bin.values(0),
            },
            description="[CK-FILL-TREE] 同沿同组填充优先于命中树更新",
        ),
    ),
    goal=100.0,
    description=(
        "FG-FILL / REQ-FILL-TREE / CK-FILL-TREE: 对同一满组连续填充并记录每次牺牲路，"
        "通过驱逐探测与保留项查询与独立三位替换树模型比较。"
    ),
)

FILL_HIT_UPDATE = CoverGroupDef(
    "fill.hit_update",
    (
        CoverPointDef(
            "update_case",
            {
                "isolated_residual_payload": Bin.values(0),
                "consecutive_later_payload": Bin.values(1),
                "parallel_different_groups": Bin.values(2),
            },
            description="[CK-FILL-HIT-UPDATE] 命中树更新两级载荷时序：孤立消费残留/连续取后一笔/异组并行",
        ),
        CoverPointDef(
            "update_condition",
            {
                "prev_consume_saved_hit_true": Bin.values(0),
                "current_reply_valid_not_required": Bin.values(1),
                "group_way_from_current_reply_payload": Bin.values(2),
            },
            description="[CK-FILL-HIT-UPDATE] 更新条件为前一沿消费且未冲刷、当前保存 hit 为真，组路取当前回复载荷",
        ),
        CoverPointDef(
            "distinguish_same_edge",
            {
                "differs_from_same_edge_model": Bin.values(0),
            },
            description="[CK-FILL-HIT-UPDATE] 构造与消费当沿更新模型可区分的输入",
        ),
    ),
    goal=100.0,
    description=(
        "FG-FILL / REQ-FILL-HIT-UPDATE / CK-FILL-HIT-UPDATE: 构造孤立消费后残留载荷、"
        "连续响应取后一笔与异组并行命中后，通过后续同组驱逐牺牲路与保留项探测"
        "按两级载荷时序独立模型比较。"
    ),
)

FILL_SLICE = CoverGroupDef(
    "fill.slice",
    (
        CoverPointDef(
            "slice_index",
            {
                "slice0": Bin.values(0),
                "slice1": Bin.values(1),
                "slice2": Bin.values(2),
                "slice3": Bin.values(3),
            },
            description="[CK-FILL-SLICE] 四片 90 位存储读回",
        ),
        CoverPointDef(
            "slice_pack",
            {
                "low_data44_const1": Bin.values(0),
                "high_tag25_data20": Bin.values(1),
            },
            description="[CK-FILL-SLICE] 低片数据低 44 位+常数 1、高片 25 位标签+数据高 20 位，读回丢弃常数位",
        ),
        CoverPointDef(
            "hold_effect",
            {
                "hold_masks_normal_write": Bin.values(0),
                "hold_masks_test_write": Bin.values(1),
                "hold_allows_query_read": Bin.values(2),
            },
            description="[CK-FILL-SLICE] 分片 hold 实时屏蔽写且不禁止读",
        ),
        CoverPointDef(
            "desync",
            {
                "test_takeover_meta_physical_split": Bin.values(0),
                "slice_hold_meta_physical_split": Bin.values(1),
            },
            description="[CK-FILL-SLICE] 测试接管或分片禁写时物理写入与顶层元数据脱节",
        ),
    ),
    goal=100.0,
    description=(
        "FG-FILL / REQ-FILL-SLICE / CK-FILL-SLICE: 观察查询消费沿字节、bist 读回 "
        "bore_outdata[89:0] 与 sigFromSrams_bore_*_hold，按独立分片打包模型逐位比较。"
    ),
)

FILL_PRIORITY = CoverGroupDef(
    "fill.priority",
    (
        CoverPointDef(
            "race_kind",
            {
                "bclear_and_fill": Bin.values(0),
                "flush_and_tree_update": Bin.values(1),
                "fill_and_new_query": Bin.values(2),
            },
            description="[CK-FILL-PRIORITY] 同沿优先级竞争组合：清表+填充、冲刷+树更新、填充+新查询",
        ),
        CoverPointDef(
            "bclear_fill_effect",
            {
                "bclear_wins_bcv_set": Bin.values(0),
                "physical_write_preserved": Bin.values(1),
                "tree_update_preserved": Bin.values(2),
            },
            description="[CK-FILL-PRIORITY] 清表胜过 bcv 置位但不屏蔽物理写与树更新",
        ),
        CoverPointDef(
            "flush_effect",
            {
                "flush_keeps_same_edge_tree_update": Bin.values(0),
            },
            description="[CK-FILL-PRIORITY] 冲刷不屏蔽当沿已有树更新",
        ),
        CoverPointDef(
            "fill_query_effect",
            {
                "fill_blocks_new_read": Bin.values(0),
                "existing_read_handover_allowed": Bin.values(1),
            },
            description="[CK-FILL-PRIORITY] 填充阻止新读但已有读数仍可移交",
        ),
    ),
    goal=100.0,
    description=(
        "FG-FILL / REQ-FILL-PRIORITY / CK-FILL-PRIORITY: 在 io_csr_mbmc_BCLEAR、"
        "io_refill_valid 与新查询同沿竞争后，通过后续查询、驱逐路、bist 读回与"
        "入口就绪逐项与独立优先级模型比较。"
    ),
)

CANCEL_RESET = CoverGroupDef(
    "cancel.reset",
    (
        CoverPointDef(
            "reset_context",
            {
                "idle": Bin.values(0),
                "query_inflight": Bin.values(1),
                "reply_inflight": Bin.values(2),
                "valid_entries": Bin.values(3),
            },
            description="[CK-CANCEL-RESET, CK-IF-CLOCK-RESET] 异步 reset 拉高时的在途/有效状态",
        ),
        CoverPointDef(
            "reset_clear",
            {
                "slots_cleared": Bin.values(0),
                "history_pulses_cleared": Bin.values(1),
                "all_bcv_cleared": Bin.values(2),
                "tree_cleared": Bin.values(3),
                "array_payload_preserved": Bin.values(4),
                "ready_not_forced_low": Bin.values(5),
            },
            description=(
                "[CK-CANCEL-RESET, CK-IF-CLOCK-RESET] 异步 reset 清槽位/读与消费历史/"
                "全部 bcv/替换树、不初始化阵列且不强制拉低 io_req_ready"
            ),
        ),
        CoverPointDef(
            "post_reset",
            {
                "first_accept_without_refill": Bin.values(0),
                "first_query_miss_without_refill": Bin.values(1),
                "reset_period_handshake_ignored": Bin.values(2),
            },
            description="[CK-CANCEL-RESET] 释放后首个无填充沿可接受、未重填首查失配、复位期握手不计",
        ),
    ),
    goal=100.0,
    description=(
        "FG-CANCEL / REQ-CANCEL-RESET / CK-CANCEL-RESET: 异步拉高 reset 后立即检查 "
        "io_resp_valid、io_req_ready，释放后首个无填充主沿握手与消费沿首查结果，"
        "并用 bist 读回确认阵列旧载荷。"
    ),
)

CANCEL_FLUSH = CoverGroupDef(
    "cancel.flush",
    (
        CoverPointDef(
            "flush_source",
            {
                "sfence": Bin.values(0),
                "satp_changed": Bin.values(1),
                "vsatp_changed": Bin.values(2),
                "hgatp_changed": Bin.values(3),
                "priv_virt_changed": Bin.values(4),
                "multi_source": Bin.values(5),
            },
            description="[CK-CANCEL-FLUSH] 五源之或单独与组合触发冲刷",
        ),
        CoverPointDef(
            "flush_hold",
            {
                "single_cycle": Bin.values(0),
                "sustained_high": Bin.values(1),
            },
            description="[CK-CANCEL-FLUSH] 持续拉高逐沿生效、低电平无效果",
        ),
        CoverPointDef(
            "inflight_depth",
            {
                "d0": Bin.values(0),
                "d1": Bin.values(1),
                "d2": Bin.values(2),
            },
            description="[CK-CANCEL-FLUSH] 冲刷时在途深度 0/1/2",
        ),
        CoverPointDef(
            "flush_edge",
            {
                "pre_edge_valid_ready_handshake": Bin.values(0),
                "no_valid_after_edge": Bin.values(1),
                "same_edge_entry_handshake_no_pending": Bin.values(2),
                "resident_data_retained": Bin.values(3),
                "no_auto_retry": Bin.values(4),
                "control_realtime_not_latched": Bin.values(5),
            },
            description=(
                "[CK-CANCEL-FLUSH] 沿前已有效且就绪回复仍握手、沿后无有效回复、"
                "同沿入口可握手读阵列但不留待回复项、保留常驻数据且不自动重试、控制实时不锁存"
            ),
        ),
    ),
    goal=100.0,
    description=(
        "FG-CANCEL / REQ-CANCEL-FLUSH / CK-CANCEL-FLUSH: 观察 io_sfence_valid、"
        "io_csr_satp_changed、io_csr_vsatp_changed、io_csr_hgatp_changed、"
        "io_csr_priv_virtChanged 冲刷沿前后的 io_resp_valid/ready 握手与后续新查询结果。"
    ),
)

CANCEL_BCLEAR = CoverGroupDef(
    "cancel.bclear",
    (
        CoverPointDef(
            "bclear_effect",
            {
                "all_bcv_cleared": Bin.values(0),
                "tree_preserved": Bin.values(1),
                "reply_not_lost": Bin.values(2),
                "same_edge_query_old_snapshot": Bin.values(3),
                "later_query_sees_clear": Bin.values(4),
                "same_edge_fill_physical_write": Bin.values(5),
                "bclear_wins_bcv_set": Bin.values(6),
            },
            description=(
                "[CK-CANCEL-BCLEAR] 清表全部 bcv 置零、保留替换树与在途回复、"
                "同沿查询采样旧有效位、以后新查看到清空、同沿填充物理写仍在且清表胜出置位"
            ),
        ),
    ),
    goal=100.0,
    description=(
        "FG-CANCEL / REQ-CANCEL-BCLEAR / CK-CANCEL-BCLEAR: 在有效项与在途回复时拉高 "
        "io_csr_mbmc_BCLEAR 并构造同沿查询与同沿填充，观察回复保留、同沿/后续查询、"
        "bist 读回与驱逐行为。"
    ),
)

TEST_CMD = CoverGroupDef(
    "test.cmd",
    (
        CoverPointDef(
            "activated_source",
            {
                "bore_all": Bin.values(0),
                "legal_array_0x28": Bin.values(1),
                "legal_array_0x29": Bin.values(2),
                "legal_array_0x2a": Bin.values(3),
                "legal_array_0x2b": Bin.values(4),
                "illegal_array": Bin.values(5),
            },
            description="[CK-TEST-CMD] activated = bore_all | (bore_req & bore_array in 0x28..0x2B)",
        ),
        CoverPointDef(
            "ack_delay",
            {
                "ack_one_cycle_after_req": Bin.values(0),
                "no_ack_when_no_req": Bin.values(1),
            },
            description="[CK-TEST-CMD] bore_req 延迟一拍形成 bore_ack",
        ),
        CoverPointDef(
            "cmd_latch",
            {
                "latch_when_read_or_write_enabled": Bin.values(0),
                "no_latch_without_enable": Bin.values(1),
                "sample_each_rising_edge": Bin.values(2),
            },
            description="[CK-TEST-CMD] activated 且读写使能时锁存两地址/掩码/写数，每主沿独立采样",
        ),
        CoverPointDef(
            "addr_rule",
            {
                "read_uses_addr_rd_low5": Bin.values(0),
                "write_uses_addr_rd_low5": Bin.values(1),
                "addr_latched_not_driving_array": Bin.values(2),
                "dual_addr_distinct": Bin.values(3),
            },
            description="[CK-TEST-CMD] 读写均用读地址低五位，普通地址虽锁存但不驱动阵列",
        ),
        CoverPointDef(
            "enable_update",
            {
                "write_enable": Bin.values(0),
                "read_enable": Bin.values(1),
                "both_disabled": Bin.values(2),
            },
            description="[CK-TEST-CMD] activated 时更新选择片号/广播/读写使能",
        ),
    ),
    goal=100.0,
    description=(
        "FG-TEST / REQ-TEST-CMD / CK-TEST-CMD: 按主沿序列驱动 bore_all、bore_req、"
        "bore_array、bore_writeen/bore_readen、bore_addr/bore_addr_rd、bore_be、"
        "bore_indata，逐主沿采样 bore_ack、bore_outdata 与后续 bist 读回。"
    ),
)

TEST_ACCESS = CoverGroupDef(
    "test.access",
    (
        CoverPointDef(
            "slice_select",
            {
                "slice0": Bin.values(0),
                "slice1": Bin.values(1),
                "slice2": Bin.values(2),
                "slice3": Bin.values(3),
                "broadcast": Bin.values(4),
            },
            description="[CK-TEST-ACCESS] 选中片与广播片执行已存命令",
        ),
        CoverPointDef(
            "byte_enable",
            {
                "be0": Bin.values(0),
                "be1": Bin.values(1),
                "be2": Bin.values(2),
                "be3": Bin.values(3),
            },
            description="[CK-TEST-ACCESS] 两位段掩码 0..3",
        ),
        CoverPointDef(
            "hold_state",
            {
                "hold_off": Bin.values(0),
                "hold_on": Bin.values(1),
            },
            description="[CK-TEST-ACCESS] 分片 hold 电平",
        ),
        CoverPointDef(
            "access_op",
            {
                "write": Bin.values(0),
                "read": Bin.values(1),
            },
            description="[CK-TEST-ACCESS] 测试写与门控读回",
        ),
        CoverPointDef(
            "read_timing",
            {
                "gate_edge_registers_addr": Bin.values(0),
                "next_gate_edge_saves_90bit": Bin.values(1),
            },
            description="[CK-TEST-ACCESS] 测试读在门控沿登记地址、下一门控沿按前次读使能保存 90 位结果",
        ),
        CoverPointDef(
            "outdata_mux",
            {
                "selected_single": Bin.values(0),
                "broadcast_not_widening": Bin.values(1),
                "no_match_zero": Bin.values(2),
                "bitwise_or": Bin.values(3),
            },
            description="[CK-TEST-ACCESS] bore_outdata 按已存编号单选并按位或、广播不扩大读回选择、无匹配输出零",
        ),
        CoverPointDef(
            "ack_semantics",
            {
                "ack_not_data_valid": Bin.values(0),
                "ack_not_write_success": Bin.values(1),
            },
            description="[CK-TEST-ACCESS] bore_ack 既非数据有效也非写成功",
        ),
    ),
    (
        CrossDef(
            "byte_enable_x_hold",
            ("byte_enable", "hold_state"),
            description="[CK-TEST-ACCESS] 两位段掩码 0..3 × 分片禁写（COV-TEST）",
        ),
    ),
    goal=100.0,
    description=(
        "FG-TEST / REQ-TEST-ACCESS / CK-TEST-ACCESS: 采样命令后由门控沿执行选中片与"
        "广播写读，观察 bore_ack、bore_outdata[89:0] 与后续 bist 读回，按独立分片模型比较。"
    ),
)

TEST_GATE = CoverGroupDef(
    "test.gate",
    (
        CoverPointDef(
            "gate_handover",
            {
                "request_withdrawn_main_edge": Bin.values(0),
                "single_cycle_no_following_gate": Bin.values(1),
                "normal_source_un_taken": Bin.values(2),
                "low_phase_latch_high_phase_pass": Bin.values(3),
            },
            description=(
                "[CK-TEST-GATE] 请求撤销经主沿解除接管、单拍请求未必有后续门控沿、"
                "未接管使用正常源、低相锁存高相通过"
            ),
        ),
        CoverPointDef(
            "hold_live",
            {
                "hold_blocks_write": Bin.values(0),
                "hold_allows_read": Bin.values(1),
            },
            description="[CK-TEST-GATE] hold 实时禁写不禁读",
        ),
    ),
    goal=100.0,
    description=(
        "FG-TEST / REQ-TEST-GATE / CK-TEST-GATE: 分别及组合驱动正常读、填充、当前测试"
        "请求与 cg_bore_cgen（四源组合由 if.clock_reset.gate_source_mask 共享计数），"
        "变化分片旁路/辅助时钟/多周期保持/局部时钟控制与 hold，检查门控访问时刻。"
    ),
)

TEST_ILLEGAL = CoverGroupDef(
    "test.illegal",
    (
        CoverPointDef(
            "illegal_case",
            {
                "illegal_array_not_broadcast": Bin.values(0),
                "illegal_array_broadcast": Bin.values(1),
                "bore_all_only": Bin.values(2),
                "reset_during_test_history": Bin.values(3),
            },
            description="[CK-TEST-ILLEGAL] 非法编号（未广播/已广播）、单独广播与在途复位",
        ),
        CoverPointDef(
            "illegal_effect",
            {
                "ack_still_generated": Bin.values(0),
                "old_selection_and_cmd_preserved": Bin.values(1),
                "old_op_reused": Bin.values(2),
                "bore_all_loads_without_ack": Bin.values(3),
                "reset_clears_cmd_ack_read_history": Bin.values(4),
                "read_register_not_guaranteed_cleared": Bin.values(5),
            },
            description=(
                "[CK-TEST-ILLEGAL] 非法编号仍应答、未广播保留旧选择与命令并可能重用旧操作、"
                "单独广播装载但不单独应答、复位异步清命令/应答/读历史"
            ),
        ),
    ),
    goal=100.0,
    description=(
        "FG-TEST / REQ-TEST-ILLEGAL / CK-TEST-ILLEGAL: 施加非法编号请求（未广播与"
        "已广播）、单独 bore_all 及在途复位，逐主沿比较 bore_ack 与 bore_outdata 的"
        "保持/复用/清零行为。"
    ),
)

FORMAL_DEFINITIONS = {
    "if.clock_reset": IF_CLOCK_RESET,
    "lookup.handshake": LOOKUP_HANDSHAKE,
    "lookup.match": LOOKUP_MATCH,
    "lookup.bytesel": LOOKUP_BYTESEL,
    "lookup.pipeline": LOOKUP_PIPELINE,
    "lookup.multihit": LOOKUP_MULTIHIT,
    "fill.alloc": FILL_ALLOC,
    "fill.tree": FILL_TREE,
    "fill.hit_update": FILL_HIT_UPDATE,
    "fill.slice": FILL_SLICE,
    "fill.priority": FILL_PRIORITY,
    "cancel.reset": CANCEL_RESET,
    "cancel.flush": CANCEL_FLUSH,
    "cancel.bclear": CANCEL_BCLEAR,
    "test.cmd": TEST_CMD,
    "test.access": TEST_ACCESS,
    "test.gate": TEST_GATE,
    "test.illegal": TEST_ILLEGAL,
}

CK_TO_GROUP = {
    "CK-IF-CLOCK-RESET": "if.clock_reset",
    "CK-LOOKUP-HANDSHAKE": "lookup.handshake",
    "CK-LOOKUP-MATCH": "lookup.match",
    "CK-LOOKUP-BYTESEL": "lookup.bytesel",
    "CK-LOOKUP-PIPELINE": "lookup.pipeline",
    "CK-LOOKUP-MULTIHIT": "lookup.multihit",
    "CK-FILL-ALLOC": "fill.alloc",
    "CK-FILL-TREE": "fill.tree",
    "CK-FILL-HIT-UPDATE": "fill.hit_update",
    "CK-FILL-SLICE": "fill.slice",
    "CK-FILL-PRIORITY": "fill.priority",
    "CK-CANCEL-RESET": "cancel.reset",
    "CK-CANCEL-FLUSH": "cancel.flush",
    "CK-CANCEL-BCLEAR": "cancel.bclear",
    "CK-TEST-CMD": "test.cmd",
    "CK-TEST-ACCESS": "test.access",
    "CK-TEST-GATE": "test.gate",
    "CK-TEST-ILLEGAL": "test.illegal",
}

SAMPLE_FIELDS = {
    "if.clock_reset": ("clock_phase", "gate_source_mask", "dft_control"),
    "lookup.handshake": ("ready_inputs", "accept_handshake", "post_accept_change", "takeover_ready"),
    "lookup.match": ("outcome", "hit_way", "miss_class", "miss_reply_shape"),
    "lookup.bytesel": ("hit_way", "byte_sel", "tag2_0", "bitmap_pattern"),
    "lookup.pipeline": ("inflight_depth", "backpressure", "pipeline_case", "latency_order"),
    "lookup.multihit": ("dup_alloc_ways", "priority_winner"),
    "fill.alloc": ("group_state", "alloc_way", "mask_kind", "onehot_index", "bcv_effect", "group_relation"),
    "fill.tree": ("victim_way", "tree_root_select", "tree_leaf_select", "tree_update", "same_edge_priority"),
    "fill.hit_update": ("update_case", "update_condition", "distinguish_same_edge"),
    "fill.slice": ("slice_index", "slice_pack", "hold_effect", "desync"),
    "fill.priority": ("race_kind", "bclear_fill_effect", "flush_effect", "fill_query_effect"),
    "cancel.reset": ("reset_context", "reset_clear", "post_reset"),
    "cancel.flush": ("flush_source", "flush_hold", "inflight_depth", "flush_edge"),
    "cancel.bclear": ("bclear_effect",),
    "test.cmd": ("activated_source", "ack_delay", "cmd_latch", "addr_rule", "enable_update"),
    "test.access": ("slice_select", "byte_enable", "hold_state", "access_op", "read_timing", "outdata_mux", "ack_semantics"),
    "test.gate": ("gate_handover", "hold_live"),
    "test.illegal": ("illegal_case", "illegal_effect"),
}


class BitmapCacheCoverage:
    """Instantiate every formal group and provide one transaction sampling entry."""

    def __init__(self, *, run_metadata=None, capture=True):
        self.capture = capture
        self.if_clock_reset = IF_CLOCK_RESET.instantiate(
            "BitmapCache.if.clock_reset", run_metadata=run_metadata, capture=capture
        )
        self.lookup_handshake = LOOKUP_HANDSHAKE.instantiate(
            "BitmapCache.lookup.handshake", run_metadata=run_metadata, capture=capture
        )
        self.lookup_match = LOOKUP_MATCH.instantiate(
            "BitmapCache.lookup.match", run_metadata=run_metadata, capture=capture
        )
        self.lookup_bytesel = LOOKUP_BYTESEL.instantiate(
            "BitmapCache.lookup.bytesel", run_metadata=run_metadata, capture=capture
        )
        self.lookup_pipeline = LOOKUP_PIPELINE.instantiate(
            "BitmapCache.lookup.pipeline", run_metadata=run_metadata, capture=capture
        )
        self.lookup_multihit = LOOKUP_MULTIHIT.instantiate(
            "BitmapCache.lookup.multihit", run_metadata=run_metadata, capture=capture
        )
        self.fill_alloc = FILL_ALLOC.instantiate(
            "BitmapCache.fill.alloc", run_metadata=run_metadata, capture=capture
        )
        self.fill_tree = FILL_TREE.instantiate(
            "BitmapCache.fill.tree", run_metadata=run_metadata, capture=capture
        )
        self.fill_hit_update = FILL_HIT_UPDATE.instantiate(
            "BitmapCache.fill.hit_update", run_metadata=run_metadata, capture=capture
        )
        self.fill_slice = FILL_SLICE.instantiate(
            "BitmapCache.fill.slice", run_metadata=run_metadata, capture=capture
        )
        self.fill_priority = FILL_PRIORITY.instantiate(
            "BitmapCache.fill.priority", run_metadata=run_metadata, capture=capture
        )
        self.cancel_reset = CANCEL_RESET.instantiate(
            "BitmapCache.cancel.reset", run_metadata=run_metadata, capture=capture
        )
        self.cancel_flush = CANCEL_FLUSH.instantiate(
            "BitmapCache.cancel.flush", run_metadata=run_metadata, capture=capture
        )
        self.cancel_bclear = CANCEL_BCLEAR.instantiate(
            "BitmapCache.cancel.bclear", run_metadata=run_metadata, capture=capture
        )
        self.test_cmd = TEST_CMD.instantiate(
            "BitmapCache.test.cmd", run_metadata=run_metadata, capture=capture
        )
        self.test_access = TEST_ACCESS.instantiate(
            "BitmapCache.test.access", run_metadata=run_metadata, capture=capture
        )
        self.test_gate = TEST_GATE.instantiate(
            "BitmapCache.test.gate", run_metadata=run_metadata, capture=capture
        )
        self.test_illegal = TEST_ILLEGAL.instantiate(
            "BitmapCache.test.illegal", run_metadata=run_metadata, capture=capture
        )
        self.groups = {
            "if.clock_reset": self.if_clock_reset,
            "lookup.handshake": self.lookup_handshake,
            "lookup.match": self.lookup_match,
            "lookup.bytesel": self.lookup_bytesel,
            "lookup.pipeline": self.lookup_pipeline,
            "lookup.multihit": self.lookup_multihit,
            "fill.alloc": self.fill_alloc,
            "fill.tree": self.fill_tree,
            "fill.hit_update": self.fill_hit_update,
            "fill.slice": self.fill_slice,
            "fill.priority": self.fill_priority,
            "cancel.reset": self.cancel_reset,
            "cancel.flush": self.cancel_flush,
            "cancel.bclear": self.cancel_bclear,
            "test.cmd": self.test_cmd,
            "test.access": self.test_access,
            "test.gate": self.test_gate,
            "test.illegal": self.test_illegal,
        }
        self._samplers = {
            "if.clock_reset": self._sample_if_clock_reset,
            "lookup.handshake": self._sample_lookup_handshake,
            "lookup.match": self._sample_lookup_match,
            "lookup.bytesel": self._sample_lookup_bytesel,
            "lookup.pipeline": self._sample_lookup_pipeline,
            "lookup.multihit": self._sample_lookup_multihit,
            "fill.alloc": self._sample_fill_alloc,
            "fill.tree": self._sample_fill_tree,
            "fill.hit_update": self._sample_fill_hit_update,
            "fill.slice": self._sample_fill_slice,
            "fill.priority": self._sample_fill_priority,
            "cancel.reset": self._sample_cancel_reset,
            "cancel.flush": self._sample_cancel_flush,
            "cancel.bclear": self._sample_cancel_bclear,
            "test.cmd": self._sample_test_cmd,
            "test.access": self._sample_test_access,
            "test.gate": self._sample_test_gate,
            "test.illegal": self._sample_test_illegal,
        }

    def _sample_if_clock_reset(self, fields, metadata=None):
        """Manual transaction sampling at the main rising edge / low-phase gate."""
        return self.if_clock_reset.sample(fields, metadata=metadata, details=False)

    def _sample_lookup_handshake(self, fields, metadata=None):
        """Manual transaction sampling of the accepted lookup handshake snapshot."""
        return self.lookup_handshake.sample(fields, metadata=metadata, details=False)

    def _sample_lookup_match(self, fields, metadata=None):
        """Manual transaction sampling at the io_resp_valid && io_resp_ready edge."""
        return self.lookup_match.sample(fields, metadata=metadata, details=False)

    def _sample_lookup_bytesel(self, fields, metadata=None):
        """Manual transaction sampling of the hit reply snapshot byte select."""
        return self.lookup_bytesel.sample(fields, metadata=metadata, details=False)

    def _sample_lookup_pipeline(self, fields, metadata=None):
        """Manual transaction sampling of the per-cycle lookup pipeline trace."""
        return self.lookup_pipeline.sample(fields, metadata=metadata, details=False)

    def _sample_lookup_multihit(self, fields, metadata=None):
        """Manual transaction sampling of the duplicate-alloc multi-hit result."""
        return self.lookup_multihit.sample(fields, metadata=metadata, details=False)

    def _sample_fill_alloc(self, fields, metadata=None):
        """Manual transaction sampling of the fill allocation snapshot."""
        return self.fill_alloc.sample(fields, metadata=metadata, details=False)

    def _sample_fill_tree(self, fields, metadata=None):
        """Manual transaction sampling of the replacement-tree victim snapshot."""
        return self.fill_tree.sample(fields, metadata=metadata, details=False)

    def _sample_fill_hit_update(self, fields, metadata=None):
        """Manual transaction sampling of the fill hit-update snapshot."""
        return self.fill_hit_update.sample(fields, metadata=metadata, details=False)

    def _sample_fill_slice(self, fields, metadata=None):
        """Manual transaction sampling of the fill slice packing snapshot."""
        return self.fill_slice.sample(fields, metadata=metadata, details=False)

    def _sample_fill_priority(self, fields, metadata=None):
        """Manual transaction sampling of the cancel/fill priority snapshot."""
        return self.fill_priority.sample(fields, metadata=metadata, details=False)

    def _sample_cancel_reset(self, fields, metadata=None):
        """Manual transaction sampling of the asynchronous reset snapshot."""
        return self.cancel_reset.sample(fields, metadata=metadata, details=False)

    def _sample_cancel_flush(self, fields, metadata=None):
        """Manual transaction sampling of the flush source snapshot."""
        return self.cancel_flush.sample(fields, metadata=metadata, details=False)

    def _sample_cancel_bclear(self, fields, metadata=None):
        """Manual transaction sampling of the BCLEAR snapshot."""
        return self.cancel_bclear.sample(fields, metadata=metadata, details=False)

    def _sample_test_cmd(self, fields, metadata=None):
        """Manual transaction sampling of the test command snapshot."""
        return self.test_cmd.sample(fields, metadata=metadata, details=False)

    def _sample_test_access(self, fields, metadata=None):
        """Manual transaction sampling of the test access readback snapshot."""
        return self.test_access.sample(fields, metadata=metadata, details=False)

    def _sample_test_gate(self, fields, metadata=None):
        """Manual transaction sampling of the clock-gate handover snapshot."""
        return self.test_gate.sample(fields, metadata=metadata, details=False)

    def _sample_test_illegal(self, fields, metadata=None):
        """Manual transaction sampling of the illegal test request snapshot."""
        return self.test_illegal.sample(fields, metadata=metadata, details=False)

    def record(self, group_key, metadata=None, **values):
        """Sample one observation, using -1 for points not applicable to it."""
        expected = SAMPLE_FIELDS[group_key]
        unknown = sorted(set(values) - set(expected))
        if unknown:
            raise KeyError(f"{group_key} unexpected sample fields: {unknown}")
        fields = {name: values.get(name, -1) for name in expected}
        return self._samplers[group_key](fields, metadata=metadata)

    def sample(self, group_key, fields, metadata=None):
        expected = SAMPLE_FIELDS[group_key]
        missing = [name for name in expected if name not in fields]
        if missing:
            raise KeyError(f"{group_key} missing sample fields: {missing}")
        extra = [name for name in fields if name not in expected]
        if extra:
            raise KeyError(f"{group_key} unexpected sample fields: {extra}")
        return self._samplers[group_key](fields, metadata=metadata)

    def execution_coverage(self):
        return [group for group in self.groups.values() if group.capture]

    def reports(self):
        return {key: group.report() for key, group in self.groups.items()}
