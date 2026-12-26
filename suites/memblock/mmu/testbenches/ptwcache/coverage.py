"""Functional coverage model for the PtwCache unit verification.

Formal groups below are tied to the design requirements/checkpoints
(``FG-*``/``Q-*``/``CK-*``) in ``docs/spec/design/PtwCache.md`` and to the
scenarios/behavior-matrix units in ``docs/spec/verification/PtwCache.md``.
Each point description starts with the associated ``[CK-*]`` tags and names
the observed DUT signal or transaction attribute.

Sampling entrypoints at the bottom accept snapshots captured by the
environment monitor and call ``CoverGroup.sample()`` on the same group
instances that are reported in the functional coverage JSON.  The model only
declares the sampling interface; actual wiring and hit counts are verified in
the environment and execution stages.
"""

from toffee import Bin, CoverGroupDef, CoverPointDef, CrossDef


# FG-API / Q-ENV-HOLD / CK-ENV
ENV_HOLD_DEF = CoverGroupDef(
    "env_hold",
    (
        CoverPointDef(
            "q_wait_hold",
            {
                "single_cycle": Bin.values(1),
                "multi_cycle": Bin.values(2),
            },
            description=(
                "[CK-ENV] Q 有效未就绪时 valid 与 io_req_bits_* 全字段保持的连续等待拍数；"
                "来源为逐拍监视 io_req_valid/io_req_ready 与请求载荷稳定性"
            ),
        ),
        CoverPointDef(
            "w_wait_hold",
            {
                "single_cycle": Bin.values(1),
                "multi_cycle": Bin.values(2),
            },
            description=(
                "[CK-ENV] W 有效未就绪时 io_bitmap_wakeup_valid 与 setIndex/tag/way_info/"
                "pte_index/check_success/s2xlate 保持的连续等待拍数"
            ),
        ),
        CoverPointDef(
            "f_invalid_level_zero",
            {
                "all_zero": Bin.values(0),
            },
            description=(
                "[CK-ENV] io_refill_valid=0 拍五个 io_refill_bits_levelOH_* 全零；"
                "来源为逐拍采样 F 有效与五个层选"
            ),
        ),
        CoverPointDef(
            "ctx_sync",
            {
                "stable_consistent": Bin.values(1),
            },
            description=(
                "[CK-ENV] io_csr_dup_0/1/2 上下文在存活期一致且稳定；"
                "来源为逐拍比较三副本上下文与合法变更沿"
            ),
        ),
    ),
    goal=100.0,
    description=(
        "FG-API Q-ENV-HOLD (CK-ENV): 逐拍核对 Q/W 等待保持、F 无效层选清零与三副本上下文一致；"
        "对应验证场景 S-ENV-HOLD"
    ),
)


# FG-API / Q-FLOW-ORDER / CK-ORDER
ORDER_DEF = CoverGroupDef(
    "flow_order",
    (
        CoverPointDef(
            "q_latency",
            {
                "three_cycles": Bin.values(3),
            },
            description=(
                "[CK-ORDER] 空管线无阻塞时 Q 握手沿到 R 消费沿的拍数（3 拍）；"
                "来源为独立握手历史记录接受拍与消费拍"
            ),
        ),
        CoverPointDef(
            "accepted_sequence",
            {
                "ordered_pair": Bin.values(2),
                "ordered_triple": Bin.values(3),
                "ordered_full4": Bin.values(4),
            },
            description=(
                "[CK-ORDER] 连续接受并按接受顺序返回的查询笔数（2/3/4 笔）；"
                "来源为 Q/R 握手沿按身份逐笔对账"
            ),
        ),
        CoverPointDef(
            "r_hold_valid",
            {
                "hold_single": Bin.values(1),
                "hold_multi": Bin.values(2),
            },
            description=(
                "[CK-ORDER] R 等待期间 io_resp_valid 保持为高的连续拍数；"
                "来源为 io_resp_valid/io_resp_ready 逐拍采样"
            ),
        ),
        CoverPointDef(
            "r_hold_identity",
            {
                "identity_held": Bin.values(1),
            },
            description=(
                "[CK-ORDER] R 等待期间 io_resp_bits_req_info_* 保持队首身份不变；"
                "来源为等待拍响应身份与独立队首身份比较"
            ),
        ),
        CoverPointDef(
            "full_window_block",
            {
                "fourth_blocked": Bin.values(1),
            },
            description=(
                "[CK-ORDER] 三槽满且无同拍消费时第四笔 Q 被阻塞（io_req_ready=0）；"
                "来源为在途计数与 io_req_valid/io_req_ready 采样"
            ),
        ),
        CoverPointDef(
            "same_cycle_swap",
            {
                "swapped": Bin.values(1),
            },
            description=(
                "[CK-ORDER] 满窗同拍 R 消费时第四笔 Q 被接受换入；"
                "来源为同一上升沿 Q 与 R 握手历史"
            ),
        ),
        CoverPointDef(
            "drain_no_loss",
            {
                "all_returned_once": Bin.values(1),
            },
            description=(
                "[CK-ORDER] 排空后所有已接受查询恰好返回一次且无多余响应；"
                "来源为独立握手历史队列对账"
            ),
        ),
    ),
    goal=100.0,
    description=(
        "FG-API Q-FLOW-ORDER (CK-ORDER): 三槽容量、三拍时延、同拍换入、等待保持与有序无丢单；"
        "对应验证场景 S-ORDER-BASIC / S-ORDER-FULL4 / S-ORDER-HOLD"
    ),
)


# FG-API / Q-FLOW-ARB / CK-ARB
ARB_DEF = CoverGroupDef(
    "flow_arb",
    (
        CoverPointDef(
            "arb_combo",
            {
                "q_only": Bin.values(0),
                "f_only": Bin.values(1),
                "w_only": Bin.values(2),
                "f_and_w": Bin.values(3),
            },
            description=(
                "[CK-ARB] io_req_valid 下 F/W 有效组合（仅 Q、仅 F、仅 W、F 与 W 同时）；"
                "来源为沿前采样 io_req_valid/io_refill_valid/io_bitmap_wakeup_valid"
            ),
        ),
        CoverPointDef(
            "w_ready_gate",
            {
                "w_ready_high": Bin.values(0),
                "w_ready_low_fw": Bin.values(1),
            },
            description=(
                "[CK-ARB] io_bitmap_wakeup_ready 与 W/F 有效组合：F 与 W 同时有效时为低；"
                "来源为沿前采样 W.ready/W.valid/F.valid"
            ),
        ),
        CoverPointDef(
            "q_ready_block",
            {
                "unblocked": Bin.values(0),
                "blocked_by_f": Bin.values(1),
                "blocked_by_w": Bin.values(2),
            },
            description=(
                "[CK-ARB] io_req_ready 在无竞争/有效 F/有效 W 下的阻塞归属；"
                "来源为沿前采样 io_req_ready 与 F/W 有效"
            ),
        ),
        CoverPointDef(
            "class_capacity",
            {
                "class0": Bin.values(0),
                "class1": Bin.values(1),
                "class2": Bin.values(2),
                "class3": Bin.values(3),
            },
            description=(
                "[CK-ARB] 四种 io_req_bits_req_info_s2xlate 编码下入口容量与接受行为不变；"
                "来源为 Q 握手与类别采样"
            ),
        ),
        CoverPointDef(
            "bitmap_off_contention",
            {
                "bme_off_w_blocks_q": Bin.values(0),
                "cmode_on_w_blocks_q": Bin.values(1),
            },
            description=(
                "[CK-ARB] 位图关闭（mbmc_BME=0 或 mbmc_CMODE=1）时外部有效 W 仍阻塞 Q；"
                "来源为沿前采样 io_csr_dup_0_mbmc_*、W.valid 与 Q.ready"
            ),
        ),
        CoverPointDef(
            "no_extra_ready",
            {
                "only_q_w_ready": Bin.values(1),
            },
            description=(
                "[CK-ARB] 除 Q/W 外无其他公开目标 ready 参与仲裁；"
                "来源为顶层端口核对与仲裁观察"
            ),
        ),
    ),
    goal=100.0,
    description=(
        "FG-API Q-FLOW-ARB (CK-ARB): Q/W/F 仲裁公式、W.ready 门控、类别无关容量与位图关闭争用；"
        "对应验证场景 S-ARB-READY / S-ARB-BITMAP-OFF"
    ),
)


# FG-API / Q-FLOW-ARB / CK-STALL (COV-WAIT)
STALL_DEF = CoverGroupDef(
    "flow_stall",
    (
        CoverPointDef(
            "wait_source",
            {
                "q": Bin.values(0),
                "w": Bin.values(1),
                "r": Bin.values(2),
            },
            description=(
                "[CK-STALL] 有效未就绪的等待端（Q/W/R）；"
                "来源为逐拍采样 valid 与 ready 的握手对"
            ),
        ),
        CoverPointDef(
            "wait_duration",
            {
                "single_cycle": Bin.values(1),
                "multi_cycle": Bin.values(2),
            },
            description=(
                "[CK-STALL] 单拍等待与多拍持续等待；"
                "来源为逐拍等待计数器"
            ),
        ),
        CoverPointDef(
            "stall_cause",
            {
                "full_window": Bin.values(0),
                "refill_contention": Bin.values(1),
            },
            description=(
                "[CK-STALL] 等待成因：满窗背压或回填/唤醒竞争；"
                "来源为在途计数与 F/W 有效状态采样"
            ),
        ),
    ),
    (
        CrossDef(
            "wait_source_x_duration",
            ("wait_source", "wait_duration"),
            description=(
                "[CK-STALL] 等待端 × 持续拍数组合，确认 COV-WAIT 满窗/回填竞争/单拍/多拍各箱；"
                "忽略取消拍与缺历史拍"
            ),
        ),
    ),
    goal=100.0,
    description=(
        "FG-API Q-FLOW-ARB / COV-WAIT (CK-STALL): 统计 Q/W/R 有效未就绪拍、等待端与持续拍数；"
        "对应验证场景 S-STALL-WAIT"
    ),
)


# FG-CORE / Q-STORE-FILL / CK-FILL (F-side, COV-HIT)
FILL_DEF = CoverGroupDef(
    "store_fill",
    (
        CoverPointDef(
            "level_select",
            {
                "empty": Bin.values(0),
                "l0": Bin.values(1),
                "sp": Bin.values(2),
                "l1": Bin.values(3),
                "l2": Bin.values(4),
                "l3": Bin.values(5),
            },
            description=(
                "[CK-FILL] io_refill_valid 拍的五选一层选（空选/L0/SP/L1/L2/L3）；"
                "来源为 io_refill_bits_levelOH_* 采样"
            ),
        ),
        CoverPointDef(
            "level_replica",
            {
                "l0_dup0": Bin.values(0),
                "sp_dup0": Bin.values(1),
                "l1_dup1": Bin.values(2),
                "l2_dup2": Bin.values(3),
                "l3_dup2": Bin.values(4),
            },
            description=(
                "[CK-FILL] 层选与上下文副本归属：L0/SP 用副本零、L1 用副本一、L2/L3 用副本二；"
                "来源为层选与 req_info_dup_* 匹配采样"
            ),
        ),
        CoverPointDef(
            "l0_way_kind",
            {
                "empty_way": Bin.values(0),
                "victim_tree": Bin.values(1),
            },
            description=(
                "[CK-FILL] L0 组内有空路时优先选最低空路，满组按三位替换树选路；"
                "来源为 io_l0_way_info 与组路模型"
            ),
        ),
        CoverPointDef(
            "fill_decision",
            {
                "written_leaf": Bin.values(0),
                "empty_select_nowrite": Bin.values(1),
                "pte_invalid_nowrite": Bin.values(2),
                "fvalid_not_write": Bin.values(3),
            },
            description=(
                "[CK-FILL] 回填写判据：合法叶写入、空选不写、PTE 不合格不写、F.valid 阻读不单独证明写入；"
                "来源为 F 拍输入与后继查询命中"
            ),
        ),
        CoverPointDef(
            "sp_convert",
            {
                "not_sp": Bin.values(0),
                "converted_sp": Bin.values(1),
            },
            description=(
                "[CK-FILL] 零层 N=1 且 PTE[13:10]=8 的定点叶转作 SP 候选与否；"
                "来源为回填层选与 PTE 字段采样"
            ),
        ),
        CoverPointDef(
            "pbmt_select",
            {
                "class02_mpbmt": Bin.values(0),
                "class13_hpbmt": Bin.values(1),
            },
            description=(
                "[CK-FILL] 实时类别 1/3 选虚拟化 PBMTE，类别 0/2 选机器 PBMTE；"
                "来源为类别与 io_csr_mPBMTE/io_csr_hPBMTE 采样"
            ),
        ),
        CoverPointDef(
            "bitmap_gate",
            {
                "disabled": Bin.values(0),
                "enabled": Bin.values(1),
            },
            description=(
                "[CK-FILL] 位图使能 = mbmc_BME 且非 mbmc_CMODE；关闭不推出存储清零；"
                "来源为 mbmc_BME/mbmc_CMODE 采样"
            ),
        ),
        CoverPointDef(
            "flush_priority",
            {
                "flush_blocks_refill": Bin.values(1),
                "control_other_layer_written": Bin.values(2),
            },
            description=(
                "[CK-FILL] 同拍/相邻拍冲刷优先于相应回填，未被覆盖目标仍生效；"
                "来源为冲刷指示与回填目标层采样"
            ),
        ),
    ),
    goal=100.0,
    description=(
        "FG-CORE Q-STORE-FILL / COV-HIT (CK-FILL): F 有效拍层选、副本、组路、写判据、PBMTE/位图门控与冲刷优先；"
        "对应验证场景 S-FILL-*"
    ),
)


# FG-CORE / Q-STORE-FILL / CK-FILL (W-side bitmap update)
WBITMAP_DEF = CoverGroupDef(
    "store_w_bitmap",
    (
        CoverPointDef(
            "w_timing",
            {
                "n_handshake": Bin.values(0),
                "n1_register": Bin.values(1),
                "n2_update": Bin.values(2),
            },
            description=(
                "[CK-FILL] W 握手拍 n、n+1 登记匹配/检查、n+2 可更新选中位的时序阶段；"
                "来源为 io_bitmap_wakeup_* 握手与后继逐拍观察"
            ),
        ),
        CoverPointDef(
            "w_update_result",
            {
                "match_set": Bin.values(0),
                "clear_priority": Bin.values(1),
                "unselected_hold": Bin.values(2),
                "live_context_match": Bin.values(3),
                "flush_cancel": Bin.values(4),
            },
            description=(
                "[CK-FILL] W 位图更新结果：匹配置位、清位优先于匹配、未选中位保持、实时上下文匹配、n/n+1 冲刷取消；"
                "来源为 W 握手后逐拍响应/跳转字段间接观察"
            ),
        ),
    ),
    goal=100.0,
    description=(
        "FG-CORE Q-STORE-FILL / COV-HIT (CK-FILL): W 握手后的匹配检查登记与位图更新时序及优先级；"
        "对应验证场景 S-FILL-W-BITMAP"
    ),
)


# FG-CORE / Q-RESULT-ROUTE / CK-ROUTE (COV-HIT)
ROUTE_DEF = CoverGroupDef(
    "route_result",
    (
        CoverPointDef(
            "hit_layer",
            {
                "miss": Bin.values(0),
                "l0": Bin.values(1),
                "sp": Bin.values(2),
                "l1": Bin.values(3),
                "l2": Bin.values(4),
                "l3": Bin.values(5),
            },
            description=(
                "[CK-ROUTE] R 消费拍命中的层级或未命中；"
                "来源为 io_resp_bits_hit 与 toFsm_*Hit/stage1_entry 字段采样"
            ),
        ),
        CoverPointDef(
            "s2xlate_class",
            {
                "class0": Bin.values(0),
                "class1": Bin.values(1),
                "class2": Bin.values(2),
                "class3": Bin.values(3),
            },
            description=(
                "[CK-ROUTE] 请求翻译类别 io_req_bits_req_info_s2xlate 0/1/2/3；"
                "来源为 Q 接受身份与响应回显采样"
            ),
        ),
        CoverPointDef(
            "hptw_req",
            {
                "non_hptw": Bin.values(0),
                "hptw": Bin.values(1),
            },
            description=(
                "[CK-ROUTE] 请求是否为 HPTW（io_req_bits_isHptwReq）及 toHptw_* 字段观察；"
                "来源为 Q 身份与 R 字段采样"
            ),
        ),
        CoverPointDef(
            "stage1_hit",
            {
                "stage1_0": Bin.values(0),
                "stage1_1": Bin.values(1),
            },
            description=(
                "[CK-ROUTE] 类别 3 第一阶段命中 io_resp_bits_toFsm_stage1Hit=H；"
                "来源为 R 消费拍采样"
            ),
        ),
        CoverPointDef(
            "final_hit",
            {
                "hit_0": Bin.values(0),
                "hit_1": Bin.values(1),
            },
            description=(
                "[CK-ROUTE] 总命中 io_resp_bits_hit=H 且（非 A 或 G）；"
                "来源为 R 消费拍采样"
            ),
        ),
        CoverPointDef(
            "gpf",
            {
                "gpf_0": Bin.values(0),
                "gpf_1": Bin.values(1),
            },
            weight=0,
            description=(
                "[CK-ROUTE] HPTW 客体故障 io_resp_bits_toHptw_resp_gpf=G 的诊断观测；"
                "来源为 R 消费拍采样。任务 COV-HIT 目标未要求 gpf 分布，且已确认 "
                "BUG-001 使 gpf=1 不可达，保留 weight=0 诊断点与 M-ROUTE-DUAL-GPF 的 FAIL"
            ),
        ),
        CoverPointDef(
            "prefetch",
            {
                "prefetch_0": Bin.values(0),
                "prefetch_1": Bin.values(1),
            },
            description=(
                "[CK-ROUTE] 命中叶预取标志 io_resp_bits_toFsm_prefetch 为 L0/SP 预取之或；"
                "来源为 R 消费拍采样"
            ),
        ),
        CoverPointDef(
            "middle_prompt",
            {
                "l1": Bin.values(1),
                "l2": Bin.values(2),
                "l3": Bin.values(3),
            },
            description=(
                "[CK-ROUTE] 普通中间层提示 io_resp_bits_toFsm_l1/l2/l3Hit 置位；"
                "来源为 R 消费拍采样"
            ),
        ),
        CoverPointDef(
            "ppn_priority",
            {
                "l1_over_l2": Bin.values(1),
                "l2_over_l3": Bin.values(2),
            },
            description=(
                "[CK-ROUTE] 多层中间命中时普通页号优先级 L1 > L2 > L3；"
                "来源为 R 消费拍 toFsm_ppn 与各层命中采样"
            ),
        ),
        CoverPointDef(
            "bypass_kind",
            {
                "none": Bin.values(0),
                "pulse_first_beat": Bin.values(1),
                "withdrawn_second_beat": Bin.values(2),
                "exclude_hit_layer": Bin.values(3),
                "class3_no_ordinary": Bin.values(4),
                "hptw_self_record": Bin.values(5),
                "non_hptw_no_hptw_bypass": Bin.values(6),
            },
            description=(
                "[CK-ROUTE] 普通/HPTW 旁路：阻塞首拍当拍提示、次拍撤销、排除已命中层、类别 3 不参与普通旁路、HPTW 自身记录；"
                "来源为 R 等待拍与消费拍 io_resp_bits_bypassed/toHptw_bypassed 采样"
            ),
        ),
        CoverPointDef(
            "match_condition",
            {
                "f_valid": Bin.values(0),
                "replica0_layer": Bin.values(1),
                "class_normalized": Bin.values(2),
                "vpn_bits": Bin.values(3),
                "no_wait_write": Bin.values(4),
            },
            description=(
                "[CK-ROUTE] 当拍匹配条件：F.valid、副本零层号、类别归一相等、对应 VPN 位域逐层相同、无须等写成功；"
                "来源为 F 拍与阻塞 R 等待拍组合采样"
            ),
        ),
        CoverPointDef(
            "bitmap_jmp",
            {
                "l0_only": Bin.values(1),
                "sp_only": Bin.values(2),
                "both": Bin.values(3),
                "bitmap_off_no_jmp": Bin.values(4),
            },
            description=(
                "[CK-ROUTE] 普通位图跳转为 L0 与 SP 跳转之或，位图关闭不产生由该门的跳转；"
                "来源为 R 消费拍 bitmapCheck_jmp_bitmap_check 采样"
            ),
        ),
        CoverPointDef(
            "bitmap_pte_select",
            {
                "sp_pte_priority": Bin.values(1),
                "vpn_low3_pte": Bin.values(2),
            },
            description=(
                "[CK-ROUTE] SP 跳转优先选 SP PTE，否则按 VPN 低三位取 ptes 对应项；"
                "来源为 toFsm_bitmapCheck_pte/ptes 与 SPlevel/fromSP 采样"
            ),
        ),
        CoverPointDef(
            "realtime_vmid",
            {
                "vmid_updated_at_consume": Bin.values(1),
            },
            description=(
                "[CK-ROUTE] stage1_entry_0_vmid 与 toHptw_resp_entry_vmid 取消费拍当前副本零 hgatp_vmid 低 14 位；"
                "来源为阻塞期间上下文变化与消费拍采样"
            ),
        ),
        CoverPointDef(
            "identity_hold",
            {
                "identity_stable": Bin.values(1),
            },
            description=(
                "[CK-ROUTE] 等待期间响应身份保持已锁存请求身份，不被实时字段替换；"
                "来源为等待拍 io_resp_bits_req_info_* 与接受身份比较"
            ),
        ),
        CoverPointDef(
            "prompt_no_extra",
            {
                "one_response_per_request": Bin.values(1),
            },
            description=(
                "[CK-ROUTE] 提示不产生额外响应，消费数等于接受数；"
                "来源为 Q/R 握手计数对账"
            ),
        ),
        CoverPointDef(
            "canceled_fields",
            {
                "canceled_slot_no_hit": Bin.values(1),
            },
            description=(
                "[CK-ROUTE] 取消后旧槽字段不作新响应命中或旁路；"
                "来源为冲刷/复位后新响应字段采样"
            ),
        ),
    ),
    goal=100.0,
    description=(
        "FG-CORE Q-RESULT-ROUTE / COV-HIT (CK-ROUTE): 命中层级、H/A/G、中间提示与页号优先、预取、"
        "旁路、当拍匹配、位图跳转/PTE 选择、实时字段与取消后字段；对应验证场景 S-ROUTE-*"
    ),
)


# FG-CORE / Q-PERF-METER / CK-COUNT
PERF_DEF = CoverGroupDef(
    "perf_meter",
    (
        CoverPointDef(
            "ch6_q_wait",
            {
                "idle": Bin.values(0),
                "single_cycle": Bin.values(1),
                "multi_cycle": Bin.values(2),
            },
            description=(
                "[CK-COUNT] io_perf_6_value 对应两拍前 Q valid 且非 ready 的等待事件；"
                "来源为两拍前采样历史与 M 通道值逐拍比较"
            ),
        ),
        CoverPointDef(
            "ch7_r_wait",
            {
                "idle": Bin.values(0),
                "single_cycle": Bin.values(1),
                "multi_cycle": Bin.values(2),
            },
            description=(
                "[CK-COUNT] io_perf_7_value 对应两拍前 R valid 且非 ready 的等待事件；"
                "来源为两拍前采样历史与 M 通道值逐拍比较"
            ),
        ),
        CoverPointDef(
            "consume_source",
            {
                "source2_filtered": Bin.values(2),
                "source_non2_counted": Bin.values(1),
            },
            description=(
                "[CK-COUNT] io_perf_0_value 排除来源 2 后的 R 消费事件，来源过滤不影响通道 6/7；"
                "来源为两拍前 R 消费身份 source 与通道 0 值比较"
            ),
        ),
        CoverPointDef(
            "ch1_l2",
            {
                "hit": Bin.values(1),
            },
            description=(
                "[CK-COUNT] 通道 1：基础访问普通 L2 且无 L1 且未总命中；"
                "来源为两拍前消费响应字段与 io_perf_1_value"
            ),
        ),
        CoverPointDef(
            "ch2_l1",
            {
                "hit": Bin.values(1),
            },
            description=(
                "[CK-COUNT] 通道 2：基础访问普通 L1 且未总命中；"
                "来源为两拍前消费响应字段与 io_perf_2_value"
            ),
        ),
        CoverPointDef(
            "ch3_l0",
            {
                "hit": Bin.values(1),
            },
            description=(
                "[CK-COUNT] 通道 3：L0 命中；"
                "来源为两拍前消费响应字段与 io_perf_3_value"
            ),
        ),
        CoverPointDef(
            "ch4_sp",
            {
                "hit": Bin.values(1),
            },
            description=(
                "[CK-COUNT] 通道 4：SP 命中；"
                "来源为两拍前消费响应字段与 io_perf_4_value"
            ),
        ),
        CoverPointDef(
            "ch5_total_hit",
            {
                "hit": Bin.values(1),
            },
            description=(
                "[CK-COUNT] 通道 5：总命中；"
                "来源为两拍前消费响应字段与 io_perf_5_value"
            ),
        ),
        CoverPointDef(
            "align_two_cycle",
            {
                "aligned": Bin.values(1),
            },
            description=(
                "[CK-COUNT] 八路事件两级寄存按两拍前采样对齐；"
                "来源为逐拍采样历史与 io_perf_0..7_value 比较"
            ),
        ),
        CoverPointDef(
            "reset_history",
            {
                "after_two_cycles": Bin.values(1),
            },
            description=(
                "[CK-COUNT] 复位后先积累两拍可信历史再比较，前两拍不作可信比较；"
                "来源为复位释放拍计数与 M 通道观察"
            ),
        ),
    ),
    goal=100.0,
    description=(
        "FG-CORE Q-PERF-METER (CK-COUNT): 八路 6 位零扩展单拍事件、两级寄存两拍对齐、来源过滤与复位历史；"
        "对应验证场景 S-PERF-WAIT / S-PERF-BASE / S-PERF-HISTORY"
    ),
)


# FG-RECOVERY / Q-CLEAR-RESET / CK-CANCEL (COV-KILL)
CLEAR_DEF = CoverGroupDef(
    "clear_reset",
    (
        CoverPointDef(
            "cancel_type",
            {
                "reset": Bin.values(0),
                "fence": Bin.values(1),
                "root_change": Bin.values(2),
            },
            description=(
                "[CK-CANCEL] 取消触发源：异步复位、副本零栅栏、根/虚拟化变更指示；"
                "来源为 reset/io_sfence_dup_0_valid/io_csr_dup_0_*changed 采样"
            ),
        ),
        CoverPointDef(
            "window_depth",
            {
                "depth1": Bin.values(1),
                "depth3": Bin.values(3),
            },
            description=(
                "[CK-CANCEL] 取消施加时的在途窗口深度 1 或 3；"
                "来源为接受/消费握手历史计数"
            ),
        ),
        CoverPointDef(
            "reset_effect",
            {
                "drop_rvalid": Bin.values(1),
                "release_first_latency": Bin.values(2),
                "qready_not_lowered": Bin.values(3),
                "valid_vector_cleared": Bin.values(4),
            },
            description=(
                "[CK-CANCEL] 复位效果：撤销 R.valid、释放后首笔正常时延、Q.ready 不由复位直接拉低、清有效向量；"
                "来源为复位沿前后端口与旧 VPN 查询采样"
            ),
        ),
        CoverPointDef(
            "fence_effect",
            {
                "cancel_depth": Bin.values(1),
                "cancel_priority": Bin.values(2),
                "rvalid_edge_no_comb": Bin.values(3),
                "qready_not_lowered": Bin.values(4),
                "reuse_once": Bin.values(5),
            },
            description=(
                "[CK-CANCEL] 栅栏效果：深度 1/3 取消、取消优先于同沿保留或装入、沿前 R.valid 无组合屏蔽、"
                "Q.ready 不被冲刷直接拉低、新身份只返回一次；来源为冲刷沿前后端口与身份历史"
            ),
        ),
        CoverPointDef(
            "root_effect",
            {
                "root_cancel": Bin.values(1),
                "no_change_no_trigger": Bin.values(2),
            },
            description=(
                "[CK-CANCEL] 根/虚拟化变更指示触发取消，无变更且无栅栏不触发取消路径；"
                "来源为变更指示、栅栏与在途响应采样"
            ),
        ),
    ),
    (
        CrossDef(
            "cancel_type_x_depth",
            ("cancel_type", "window_depth"),
            description=(
                "[CK-CANCEL] 取消触发源 × 窗口深度 1/3 组合，确认 COV-KILL 各组合至少一次且无旧项返回"
            ),
        ),
    ),
    goal=100.0,
    description=(
        "FG-RECOVERY Q-CLEAR-RESET / COV-KILL (CK-CANCEL): 复位/栅栏/根变更 × 窗口深度 1/3 的取消与恢复；"
        "对应验证场景 S-CLEAR-RESET / S-CLEAR-FENCE / S-CLEAR-ROOT"
    ),
)


# FG-CORE / Q-OPEN-DATA / CK-OPEN-DATA (confirmed planned sub-clause)
OPEN_BYPASS_DEF = CoverGroupDef(
    "open_bypass",
    (
        CoverPointDef(
            "zero_record_noset",
            {
                "no_set_from_zero": Bin.values(1),
                "pulse_only_visible": Bin.values(2),
            },
            description=(
                "[CK-OPEN-DATA] 从复位零值的普通等待记录在匹配回填时不置一且旁路提示可能仅当拍有效；"
                "来源为阻塞首拍/次拍 io_resp_bits_bypassed 采样"
            ),
        ),
        CoverPointDef(
            "hptw_flush_diag",
            {
                "not_observed": Bin.values(0),
                "observed": Bin.values(1),
            },
            weight=0,
            description=(
                "[CK-OPEN-DATA] HPTW 等待记录跨冲刷影响观察（诊断点，权重 0，OPEN-DATA 待架构真值表，不作为达标要求）"
            ),
        ),
    ),
    goal=100.0,
    description=(
        "FG-CORE Q-OPEN-DATA (CK-OPEN-DATA): 已确认的普通等待记录零值/当拍提示子条款；"
        "HPTW 跨冲刷影响仅保留 weight=0 诊断点，对应 S-OPEN-BYPASS"
    ),
)


# FG-CORE / Q-HPTW-PPN-WIDTH / CK-OPEN-HPTW-PPN
HPTW_PPN_DEF = CoverGroupDef(
    "hptw_ppn",
    (
        CoverPointDef(
            "low36_match",
            {
                "match": Bin.values(1),
            },
            description=(
                "[CK-OPEN-HPTW-PPN] toHptw_ppn 低 36 位与 stage1_entry 重建 PPN[35:0] 一致；"
                "来源为 R 消费拍 toHptw_ppn/toHptw_resp_entry_ppn 与 stage1_entry_* 采样"
            ),
        ),
        CoverPointDef(
            "high2_diag",
            {
                "zero": Bin.values(0),
                "nonzero": Bin.values(1),
            },
            weight=0,
            description=(
                "[CK-OPEN-HPTW-PPN] PPN[37:36] 端口裁剪观察（诊断点，权重 0，消费者合同未确认，不作为达标要求）"
            ),
        ),
    ),
    goal=100.0,
    description=(
        "FG-CORE Q-HPTW-PPN-WIDTH (CK-OPEN-HPTW-PPN): 低 36 位交叉核对，高 2 位仅诊断观察；"
        "对应验证场景 S-HPTW-PPN-XCHECK"
    ),
)


# FG-RECOVERY / Q-CLEAR-EDGE / CK-OPEN-ENV (confirmed planned sub-clauses)
CLEAR_EDGE_DEF = CoverGroupDef(
    "clear_edge",
    (
        CoverPointDef(
            "replica12_nocancel",
            {
                "replica1_change": Bin.values(1),
                "replica2_change": Bin.values(2),
            },
            description=(
                "[CK-OPEN-ENV] 仅副本一或副本二变更不清空在途查询（在途项仍返回）；"
                "来源为副本一/二变更指示与 Q/R 握手历史"
            ),
        ),
        CoverPointDef(
            "ctx_change_keep_array",
            {
                "array_kept": Bin.values(1),
            },
            description=(
                "[CK-OPEN-ENV] 副本零上下文改变但无变更/栅栏时不清除全阵列已有效项；"
                "来源为上下文改变前后命中采样"
            ),
        ),
    ),
    goal=100.0,
    description=(
        "FG-RECOVERY Q-CLEAR-EDGE (CK-OPEN-ENV): 副本一/二变更与上下文改变不清空在途/全阵列的已确认子句；"
        "对应验证场景 S-CLEAR-REPLICA12"
    ),
)


# FG-TEST / Q-TEST-ISOLATED / CK-TEST-ISO
TEST_ISO_DEF = CoverGroupDef(
    "test_isolation",
    (
        CoverPointDef(
            "d_safe",
            {
                "safe_invalid": Bin.values(1),
            },
            description=(
                "[CK-TEST-ISO] 功能场景 D 接口（BIST 两通道与 17 组 SRAM 辅助/时钟控制输入）逐拍保持安全无效值；"
                "来源为 D 引脚输入采样"
            ),
        ),
        CoverPointDef(
            "no_takeover",
            {
                "no_test_write": Bin.values(1),
            },
            description=(
                "[CK-TEST-ISO] 无测试接管或测试写副作用，功能响应/命中/回填与独立期望一致；"
                "来源为功能事务比较与 D 引脚观察"
            ),
        ),
    ),
    goal=100.0,
    description=(
        "FG-TEST Q-TEST-ISOLATED (CK-TEST-ISO): 功能场景 D 接口隔离与无测试写副作用；"
        "对应验证场景 S-TEST-ISO；Q-TEST-OPEN 为 out-of-domain 不设正式覆盖组"
    ),
)


FORMAL_GROUP_DEFS = {
    "env.hold": ENV_HOLD_DEF,
    "flow.order": ORDER_DEF,
    "flow.arb": ARB_DEF,
    "flow.stall": STALL_DEF,
    "store.fill": FILL_DEF,
    "store.w_bitmap": WBITMAP_DEF,
    "route.result": ROUTE_DEF,
    "perf.meter": PERF_DEF,
    "clear.reset": CLEAR_DEF,
    "open.bypass": OPEN_BYPASS_DEF,
    "hptw.ppn": HPTW_PPN_DEF,
    "clear.edge": CLEAR_EDGE_DEF,
    "test.isolation": TEST_ISO_DEF,
}

FORMAL_GROUPS = {
    instance: definition.instantiate(instance)
    for instance, definition in FORMAL_GROUP_DEFS.items()
}

ENV_HOLD = FORMAL_GROUPS["env.hold"]
FLOW_ORDER = FORMAL_GROUPS["flow.order"]
FLOW_ARB = FORMAL_GROUPS["flow.arb"]
FLOW_STALL = FORMAL_GROUPS["flow.stall"]
STORE_FILL = FORMAL_GROUPS["store.fill"]
STORE_W_BITMAP = FORMAL_GROUPS["store.w_bitmap"]
ROUTE_RESULT = FORMAL_GROUPS["route.result"]
PERF_METER = FORMAL_GROUPS["perf.meter"]
CLEAR_RESET = FORMAL_GROUPS["clear.reset"]
OPEN_BYPASS = FORMAL_GROUPS["open.bypass"]
HPTW_PPN = FORMAL_GROUPS["hptw.ppn"]
CLEAR_EDGE = FORMAL_GROUPS["clear.edge"]
TEST_ISOLATION = FORMAL_GROUPS["test.isolation"]


def all_groups():
    """Return the formal group instances in a stable order."""
    return [FORMAL_GROUPS[name] for name in FORMAL_GROUP_DEFS]


def sample_env_hold(*, q_wait_hold, w_wait_hold, f_invalid_level_zero, ctx_sync):
    return ENV_HOLD.sample(
        {
            "q_wait_hold": q_wait_hold,
            "w_wait_hold": w_wait_hold,
            "f_invalid_level_zero": f_invalid_level_zero,
            "ctx_sync": ctx_sync,
        }
    )


def sample_flow_order(
    *,
    q_latency,
    accepted_sequence,
    r_hold_valid,
    r_hold_identity,
    full_window_block,
    same_cycle_swap,
    drain_no_loss,
):
    return FLOW_ORDER.sample(
        {
            "q_latency": q_latency,
            "accepted_sequence": accepted_sequence,
            "r_hold_valid": r_hold_valid,
            "r_hold_identity": r_hold_identity,
            "full_window_block": full_window_block,
            "same_cycle_swap": same_cycle_swap,
            "drain_no_loss": drain_no_loss,
        }
    )


def sample_flow_arb(
    *,
    arb_combo,
    w_ready_gate,
    q_ready_block,
    class_capacity,
    bitmap_off_contention,
    no_extra_ready,
):
    return FLOW_ARB.sample(
        {
            "arb_combo": arb_combo,
            "w_ready_gate": w_ready_gate,
            "q_ready_block": q_ready_block,
            "class_capacity": class_capacity,
            "bitmap_off_contention": bitmap_off_contention,
            "no_extra_ready": no_extra_ready,
        }
    )


def sample_flow_stall(*, wait_source, wait_duration, stall_cause):
    return FLOW_STALL.sample(
        {
            "wait_source": wait_source,
            "wait_duration": wait_duration,
            "stall_cause": stall_cause,
        }
    )


def sample_store_fill(
    *,
    level_select,
    level_replica,
    l0_way_kind,
    fill_decision,
    sp_convert,
    pbmt_select,
    bitmap_gate,
    flush_priority,
):
    return STORE_FILL.sample(
        {
            "level_select": level_select,
            "level_replica": level_replica,
            "l0_way_kind": l0_way_kind,
            "fill_decision": fill_decision,
            "sp_convert": sp_convert,
            "pbmt_select": pbmt_select,
            "bitmap_gate": bitmap_gate,
            "flush_priority": flush_priority,
        }
    )


def sample_store_w_bitmap(*, w_timing, w_update_result):
    return STORE_W_BITMAP.sample(
        {
            "w_timing": w_timing,
            "w_update_result": w_update_result,
        }
    )


def sample_route_result(
    *,
    hit_layer,
    s2xlate_class,
    hptw_req,
    stage1_hit,
    final_hit,
    gpf,
    prefetch,
    middle_prompt,
    ppn_priority,
    bypass_kind,
    match_condition,
    bitmap_jmp,
    bitmap_pte_select,
    realtime_vmid,
    identity_hold,
    prompt_no_extra,
    canceled_fields,
):
    return ROUTE_RESULT.sample(
        {
            "hit_layer": hit_layer,
            "s2xlate_class": s2xlate_class,
            "hptw_req": hptw_req,
            "stage1_hit": stage1_hit,
            "final_hit": final_hit,
            "gpf": gpf,
            "prefetch": prefetch,
            "middle_prompt": middle_prompt,
            "ppn_priority": ppn_priority,
            "bypass_kind": bypass_kind,
            "match_condition": match_condition,
            "bitmap_jmp": bitmap_jmp,
            "bitmap_pte_select": bitmap_pte_select,
            "realtime_vmid": realtime_vmid,
            "identity_hold": identity_hold,
            "prompt_no_extra": prompt_no_extra,
            "canceled_fields": canceled_fields,
        }
    )


def sample_perf_meter(
    *,
    ch6_q_wait,
    ch7_r_wait,
    consume_source,
    ch1_l2,
    ch2_l1,
    ch3_l0,
    ch4_sp,
    ch5_total_hit,
    align_two_cycle,
    reset_history,
):
    return PERF_METER.sample(
        {
            "ch6_q_wait": ch6_q_wait,
            "ch7_r_wait": ch7_r_wait,
            "consume_source": consume_source,
            "ch1_l2": ch1_l2,
            "ch2_l1": ch2_l1,
            "ch3_l0": ch3_l0,
            "ch4_sp": ch4_sp,
            "ch5_total_hit": ch5_total_hit,
            "align_two_cycle": align_two_cycle,
            "reset_history": reset_history,
        }
    )


def sample_clear_reset(
    *,
    cancel_type,
    window_depth,
    reset_effect,
    fence_effect,
    root_effect,
):
    return CLEAR_RESET.sample(
        {
            "cancel_type": cancel_type,
            "window_depth": window_depth,
            "reset_effect": reset_effect,
            "fence_effect": fence_effect,
            "root_effect": root_effect,
        }
    )


def sample_open_bypass(*, zero_record_noset, hptw_flush_diag=0):
    return OPEN_BYPASS.sample(
        {
            "zero_record_noset": zero_record_noset,
            "hptw_flush_diag": hptw_flush_diag,
        }
    )


def sample_hptw_ppn(*, low36_match, high2_diag=0):
    return HPTW_PPN.sample(
        {
            "low36_match": low36_match,
            "high2_diag": high2_diag,
        }
    )


def sample_clear_edge(*, replica12_nocancel, ctx_change_keep_array):
    return CLEAR_EDGE.sample(
        {
            "replica12_nocancel": replica12_nocancel,
            "ctx_change_keep_array": ctx_change_keep_array,
        }
    )


def sample_test_isolation(*, d_safe, no_takeover):
    return TEST_ISOLATION.sample(
        {
            "d_safe": d_safe,
            "no_takeover": no_takeover,
        }
    )


SAMPLE_ENTRYPOINTS = {
    "env.hold": sample_env_hold,
    "flow.order": sample_flow_order,
    "flow.arb": sample_flow_arb,
    "flow.stall": sample_flow_stall,
    "store.fill": sample_store_fill,
    "store.w_bitmap": sample_store_w_bitmap,
    "route.result": sample_route_result,
    "perf.meter": sample_perf_meter,
    "clear.reset": sample_clear_reset,
    "open.bypass": sample_open_bypass,
    "hptw.ppn": sample_hptw_ppn,
    "clear.edge": sample_clear_edge,
    "test.isolation": sample_test_isolation,
}


_MODEL_SELFTEST_DEF = CoverGroupDef(
    "coverage_model_selftest",
    (
        CoverPointDef(
            "schema",
            {"ok": Bin.values(1)},
            description="覆盖模型 schema 自检辅助点（capture=False，非正式功能覆盖）",
        ),
    ),
)


def selftest_coverage_model():
    """Auxiliary capture=False check that the model can sample and report."""
    aux = _MODEL_SELFTEST_DEF.instantiate(
        "selftest.coverage_model", capture=False
    )
    sample = aux.sample({"schema": 1})
    report = aux.report()
    assert sample is not None, "coverage model self-test produced no sample"
    assert isinstance(report, dict) and report, "coverage model self-test report is empty"
    return report


__all__ = [
    "FORMAL_GROUP_DEFS",
    "FORMAL_GROUPS",
    "SAMPLE_ENTRYPOINTS",
    "all_groups",
    "sample_env_hold",
    "sample_flow_order",
    "sample_flow_arb",
    "sample_flow_stall",
    "sample_store_fill",
    "sample_store_w_bitmap",
    "sample_route_result",
    "sample_perf_meter",
    "sample_clear_reset",
    "sample_open_bypass",
    "sample_hptw_ppn",
    "sample_clear_edge",
    "sample_test_isolation",
    "selftest_coverage_model",
]
