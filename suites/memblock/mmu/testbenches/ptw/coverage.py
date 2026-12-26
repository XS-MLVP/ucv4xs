"""功能覆盖模型（PTW，MMU 组件 8）。

覆盖定义依据 ut_project/docs/spec/design/PTW.md（FG-ACCEPT / FG-WALK /
FG-RESULT / FG-CONTROL / FG-BOUNDARY，FC-* 与 CK-*）和
ut_project/docs/spec/verification/PTW.md（26 场景 / 107 行为矩阵行）建立。

约定：
- 每个 CoverPointDef / CrossDef 的 description 字面量开头用 ``[CK-...]``
  声明与该检查点的关联；方括号后为说明和对应场景。
- 正式功能覆盖的 goal 采用默认 100%，对应合规 DUT 在合法激励下可达的
  已确认行为；表中标为 gap / open 的观察（INFER-JUMP-BM、OPEN-CANCEL-1、
  OPEN-ENV-3）只保留 weight=0 诊断点，不计入达标要求，也不制造命中。
- 采样由 Monitor 在真实事务/事件上完成：``sample_*`` 是声明的采样入口，
  只传入本次观察到的点值，未涉及的点使用忽略值 ``na`` / ``-1``
  （不进入覆盖率分母，也不提供命中）。实际接线与命中在环境与用例阶段核验。

本模块只定义覆盖模型与采样入口，不代表任何运行已经发生或通过。
"""

from toffee import Bin, CoverGroupDef, CoverPointDef, CrossDef

FORMAL_GOAL = 100.0

NA = "na"
NA_INT = -1


def _bins(*names):
    return {name: Bin.values(name) for name in names}


def _int_bins(*values):
    return {f"value_{value}": Bin.values(value) for value in values}


# ---------------------------------------------------------------------------
# FG-ACCEPT：接受与上下文初始化（FC-ACCEPT-ONE / INIT / MODE / STAGE1）
# 采样位置：REQ 双高握手沿、占用期 io_req_ready 电平、RESP/LL 交付沿及
# 请求载荷/首个目标请求字段快照。
# ---------------------------------------------------------------------------
PTW_ACCEPT = CoverGroupDef(
    "ptw_accept",
    (
        CoverPointDef(
            "req_accept_kind",
            {
                **_bins(
                    "idle_accept",
                    "idle_target_bp_accept",
                    "busy_reject",
                    "post_resp_next_cycle_accept",
                    "post_ll_next_cycle_accept",
                    "consume_cycle_no_accept",
                ),
                "ignored_na": Bin.ignore(Bin.values(NA)),
            },
            goal=FORMAL_GOAL,
            description=(
                "[CK-ACCEPT-ONE] 空闲入口 REQ 接受、占用期拒绝、目标背压独立接受、"
                "消费/移交沿不替换上下文与下一拍恢复；场景 S-ACCEPT-ONE-SEQUENCE / "
                "S-ACCEPT-ONE-IDLE-TARGET-BP。"
            ),
        ),
        CoverPointDef(
            "req_s2xlate_mode",
            {
                **{f"mode{v}": Bin.values(v) for v in range(4)},
                "ignored_na": Bin.ignore(Bin.values(NA_INT)),
            },
            goal=FORMAL_GOAL,
            description=(
                "[CK-ACCEPT-MODE] 请求翻译模式 s2xlate 0/1/2/3 映射；"
                "场景 S-ACCEPT-MODE-GATE。"
            ),
        ),
        CoverPointDef(
            "mode_gate",
            {
                **_bins(
                    "l3hit_ignored_non_mode9",
                    "l3hit_used_mode9",
                    "jump_blocked_mode2",
                    "jump_allowed_non_mode2",
                    "h_not_requested_mode1",
                    "h_requested_mode23",
                    "ordinary_bitmap_path_mode01",
                ),
                "ignored_na": Bin.ignore(Bin.values(NA)),
            },
            goal=FORMAL_GOAL,
            description=(
                "[CK-ACCEPT-MODE] 配置门控：非模式9忽略 l3Hit、模式9采用三级起点、"
                "模式2屏蔽跳转、模式1不请求H、模式2/3走二阶段、模式0/1普通位图路径；"
                "场景 S-ACCEPT-MODE-GATE。"
            ),
        ),
        CoverPointDef(
            "init_root_level",
            {
                **_bins(
                    "satp_root",
                    "vsatp_root",
                    "start_level1_l2hit",
                    "start_level2_l3hit_mode9",
                    "start_level2_default",
                    "start_level3_miss",
                    "req_ppn_on_l2hit",
                    "csr_ppn_default",
                    "mode2_gpa_zero_extend_vpn",
                ),
                "ignored_na": Bin.ignore(Bin.values(NA)),
            },
            goal=FORMAL_GOAL,
            description=(
                "[CK-ACCEPT-INIT] 根选择（satp/vsatp）、起始层级与初始页号来源及模式2"
                "零扩展 VPN 客体页号；场景 S-ACCEPT-INIT-ROOT-LEVEL。"
            ),
        ),
        CoverPointDef(
            "init_jump",
            {
                **_bins("jump_cached_pte", "jump_sp_level", "nonjump_normal"),
                "ignored_na": Bin.ignore(Bin.values(NA)),
            },
            goal=FORMAL_GOAL,
            description=(
                "[CK-ACCEPT-INIT] 显式跳转且 s2xlate!=2 采用缓存 PTE 与给定 SPlevel，"
                "非跳转路径不受快照影响；场景 S-ACCEPT-INIT-JUMP。"
            ),
        ),
        CoverPointDef(
            "stage1_slot",
            {
                **{f"slot{v}": Bin.values(v) for v in range(8)},
                "ignored_na": Bin.ignore(Bin.values(NA_INT)),
            },
            goal=FORMAL_GOAL,
            description=(
                "[CK-ACCEPT-STAGE1] 独热 pteidx 选中槽 0..7；"
                "场景 S-ACCEPT-STAGE1-REUSE。"
            ),
        ),
        CoverPointDef(
            "stage1_level",
            {
                **{f"level{v}": Bin.values(v) for v in range(4)},
                "ignored_na": Bin.ignore(Bin.values(NA_INT)),
            },
            goal=FORMAL_GOAL,
            description=(
                "[CK-ACCEPT-STAGE1] 一级命中条目层 0..3；场景 S-ACCEPT-STAGE1-REUSE。"
            ),
        ),
        CoverPointDef(
            "stage1_n",
            {
                "n0": Bin.values(0),
                "n1": Bin.values(1),
                "ignored_na": Bin.ignore(Bin.values(NA_INT)),
            },
            goal=FORMAL_GOAL,
            description=(
                "[CK-ACCEPT-STAGE1] 一级命中条目 N=0/1 控制客体页号低四位重建；"
                "场景 S-ACCEPT-STAGE1-REUSE。"
            ),
        ),
        CoverPointDef(
            "stage1_reuse",
            {
                **_bins(
                    "reuse_fields_preserved",
                    "rebuilt_level0",
                    "rebuilt_level0_n",
                    "rebuilt_level1",
                    "rebuilt_level2",
                    "rebuilt_level3",
                    "pure_stage1_vpn_unchanged",
                    "normal_updates_vpn",
                    "jump_updates_vpn",
                ),
                "ignored_na": Bin.ignore(Bin.values(NA)),
            },
            goal=FORMAL_GOAL,
            description=(
                "[CK-ACCEPT-STAGE1] 复用八槽/索引/not_super、按层与 N 重建客体页号及"
                "VPN 更新规则；不以回填旁带代替命中槽标签；场景 S-ACCEPT-STAGE1-REUSE。"
            ),
        ),
        CoverPointDef(
            "jump_stage1_diagnostic",
            {
                "observed_jump_with_stage1hit": Bin.values("observed_jump_with_stage1hit"),
                "ignored_na": Bin.ignore(Bin.values(NA)),
            },
            weight=0,
            description=(
                "[CK-ACCEPT-INIT] 跳转与一级命中同给组合仅作观察；OPEN-ENV-1 合法性未确认，"
                "weight=0 不计入达标。"
            ),
        ),
    ),
    (
        CrossDef(
            "stage1_level_x_n",
            ("stage1_level", "stage1_n"),
            description=(
                "[CK-ACCEPT-STAGE1] 一级命中层0..3 × N=0/1 的页号重建交叉；"
                "场景 S-ACCEPT-STAGE1-REUSE。"
            ),
        ),
    ),
    goal=FORMAL_GOAL,
    description=(
        "FG-ACCEPT 功能覆盖（FC-ACCEPT-ONE / INIT / MODE / STAGE1）：观察 REQ 握手沿、"
        "占用期 req_ready、请求模式/命中/跳转字段与首个 MEM/PMP/H/BM 请求及 RESP/LL 字段。"
    ),
)


# ---------------------------------------------------------------------------
# FG-WALK：地址、目标握手与 PTE/位图判定
# （FC-WALK-ADDR / MEM-H-ACCEPT / H / PTE-FAULT / BITMAP / JUMP-BM-GATE）
# ---------------------------------------------------------------------------
PTW_WALK = CoverGroupDef(
    "ptw_walk",
    (
        CoverPointDef(
            "walk_mode",
            {
                **{f"mode{v}": Bin.values(f"mode{v}") for v in range(4)},
                "ignored_na": Bin.ignore(Bin.values(NA)),
            },
            goal=FORMAL_GOAL,
            description=(
                "[CK-WALK-ADDR, CK-ACCEPT-MODE] 需读表/二阶段请求的翻译模式0..3；"
                "场景 S-WALK-ADDR-LEVEL。"
            ),
        ),
        CoverPointDef(
            "walk_level",
            {
                **_bins("level1", "level2", "level3"),
                "ignored_na": Bin.ignore(Bin.values(NA)),
            },
            goal=FORMAL_GOAL,
            description=(
                "[CK-WALK-ADDR] 直接读表层 1/2/3；场景 S-WALK-ADDR-LEVEL / "
                "S-ACCEPT-INIT-ROOT-LEVEL。"
            ),
        ),
        CoverPointDef(
            "walk_addr_path",
            {
                **_bins(
                    "level1_vpn_17_9",
                    "level2_vpn_26_18",
                    "level3_vpn_35_27",
                    "h_for_walk_addr_mode3",
                    "h_final_mode2",
                    "h_final_stage1",
                    "pmp_addr_equals_mem_addr",
                ),
                "ignored_na": Bin.ignore(Bin.values(NA)),
            },
            goal=FORMAL_GOAL,
            description=(
                "[CK-WALK-ADDR] 48位读表地址拼接、层3实时读根、H source/gvpn 与 "
                "PMP/MEM 地址同源；场景 S-WALK-ADDR-LEVEL。"
            ),
        ),
        CoverPointDef(
            "walk_protect_mask",
            {
                **_bins(
                    "pmp_allow_mem_issued",
                    "pmp_reject_ld_af",
                    "pmp_reject_mmio_af",
                    "mem_mask_suppresses_valid",
                    "mem_mask_clear_restores",
                ),
                "ignored_na": Bin.ignore(Bin.values(NA)),
            },
            goal=FORMAL_GOAL,
            description=(
                "[CK-WALK-ADDR] PMP 允许/拒绝跳过存储访问与控制，io_mem_mask 压低与恢复 "
                "MEM 有效；场景 S-WALK-ADDR-PROTECT-MASK（PMP 精确采样时点为 OPEN-ENV-2 gap，"
                "不作本点达标前提）。"
            ),
        ),
        CoverPointDef(
            "target_return",
            {
                **_bins(
                    "mem_return_accepted",
                    "h_return_accepted",
                    "early_return_before_request_ignored",
                    "same_cycle_return_ignored",
                    "late_return_after_wait",
                    "wait_no_handshake_credit",
                ),
                "ignored_na": Bin.ignore(Bin.values(NA)),
            },
            goal=FORMAL_GOAL,
            description=(
                "[CK-WALK-TARGET-ACCEPT] MEM/H 请求-返回配对、拒绝发出前或同拍零拍返回、"
                "等待不计接受与返回沿更新；场景 S-WALK-TARGET-RETURN。"
            ),
        ),
        CoverPointDef(
            "h_merge",
            {
                **_bins(
                    "intermediate_level0_n0",
                    "intermediate_level0_n1",
                    "intermediate_level1",
                    "intermediate_level2",
                    "intermediate_level3",
                    "intermediate_no_read_gpf",
                    "final_ok",
                    "final_gpf",
                    "final_gaf",
                    "override_previous_h",
                ),
                "ignored_na": Bin.ignore(Bin.values(NA)),
            },
            goal=FORMAL_GOAL,
            description=(
                "[CK-WALK-H] 中间 H 返回层0..3/N 页号替换、无读权客体页错、最终 gpf/gaf "
                "取用与后续匹配覆盖；场景 S-WALK-H-MERGE。"
            ),
        ),
        CoverPointDef(
            "pte_parse_fault",
            {
                **_bins(
                    "leaf_valid",
                    "nonleaf_valid",
                    "pf_reserved_nonzero",
                    "pf_pbmt_3",
                    "pf_pbmt_disabled_nonzero",
                    "pf_v0",
                    "pf_write_only",
                    "pf_nonleaf_u_a_d_n",
                    "pf_nonleaf_pbmt_nonzero",
                    "pf_leaf_align_level1",
                    "pf_leaf_align_level2",
                    "pf_leaf_align_level3",
                    "pf_n_not_level0",
                    "pf_n_low4_not_8",
                    "af_high_ppn_nonzero_mode01",
                    "pbmte_machine_mode0_live",
                    "pbmte_virtual_mode23_live",
                    "pf_suppresses_af",
                    "jump_snapshot_pte_used",
                ),
                "ignored_na": Bin.ignore(Bin.values(NA)),
            },
            goal=FORMAL_GOAL,
            description=(
                "[CK-WALK-PTE] PTE 解析、页错来源、PBMTE 实时选择、叶/非叶判定、模式0/1 "
                "高八位页号访问错与 PF 抑制 AF；场景 S-WALK-PTE-FAULT。"
            ),
        ),
        CoverPointDef(
            "guest_fault",
            {
                **_bins(
                    "gpf_mode8_ppn_overflow",
                    "gpf_mode9_ppn_overflow",
                    "gaf_guest_access",
                    "first_addr_overflow_suppresses_h",
                    "existing_guest_fault_suppresses_later_check",
                    "valid_pte_fault_suppresses_guest_check",
                ),
                "ignored_na": Bin.ignore(Bin.values(NA)),
            },
            goal=FORMAL_GOAL,
            description=(
                "[CK-WALK-PTE] 客体模式8/9页号越界、首地址超界抑制H、既有客体错或有效 "
                "PTE 故障抑制后续客体检查；场景 S-WALK-PTE-GUEST。"
            ),
        ),
        CoverPointDef(
            "bitmap_check",
            {
                **_bins(
                    "bm_triggered",
                    "bm_not_triggered_disabled",
                    "bm_request_fields",
                    "bm_handshake_then_resp_ready",
                    "bm_cf0",
                    "bm_cf1",
                    "bme_cmode_live_control",
                    "bm_backpressure_hold",
                ),
                "ignored_na": Bin.ignore(Bin.values(NA)),
            },
            goal=FORMAL_GOAL,
            description=(
                "[CK-WALK-BITMAP] bitmap_enable 使能/禁用、BM 请求字段与握手顺序、CF 记录、"
                "BME/CMODE 实时控制与背压保持；场景 S-WALK-BITMAP-CHECK。"
            ),
        ),
        CoverPointDef(
            "jump_bm_diagnostic",
            {
                "jump_bm_disabled_config_observed": Bin.values(
                    "jump_bm_disabled_config_observed"
                ),
                "ignored_na": Bin.ignore(Bin.values(NA)),
            },
            weight=0,
            description=(
                "[CK-WALK-JUMP-BM] 显式跳转且 s2xlate!=2 在 bitmap_enable=0 下是否发 BM "
                "仅作观察；INFER-JUMP-BM 未确认，weight=0 不计入达标。"
            ),
        ),
    ),
    (
        CrossDef(
            "walk_mode_x_level",
            ("walk_mode", "walk_level"),
            include=tuple(
                (f"mode{m}", f"level{l}")
                for m in (0, 1, 3)
                for l in (1, 2, 3)
            ),
            description=(
                "[CK-WALK-ADDR, CK-ACCEPT-MODE] 读表模式×层级交叉；模式2为仅二阶段直接"
                "最终 H 请求，不经虚拟读表层，由 mode2 与 H 覆盖承接。"
            ),
        ),
    ),
    goal=FORMAL_GOAL,
    description=(
        "FG-WALK 功能覆盖（FC-WALK-ADDR / MEM-H-ACCEPT / H / PTE-FAULT / BITMAP）："
        "观察 MEM/PMP/H/BM 请求与返回握手、PTE 数据与响应故障/页号/权限字段。"
    ),
)


# ---------------------------------------------------------------------------
# FG-RESULT：移交、响应组装与消费（FC-RESULT-LL / RESP-VALID / ASSEMBLE）
# ---------------------------------------------------------------------------
PTW_RESULT = CoverGroupDef(
    "ptw_result",
    (
        CoverPointDef(
            "result_mode",
            {
                **{f"mode{v}": Bin.values(f"mode{v}") for v in range(4)},
                "ignored_na": Bin.ignore(Bin.values(NA)),
            },
            goal=FORMAL_GOAL,
            description=(
                "[CK-RESULT-VALID, CK-RESULT-LL] RESP/LL 交付沿观测到的翻译模式0..3；"
                "场景 S-RESULT-RESP-VALID / S-RESULT-LL-HANDOFF。"
            ),
        ),
        CoverPointDef(
            "result_terminal",
            {
                **_bins("resp_complete", "ll_handoff"),
                "ignored_na": Bin.ignore(Bin.values(NA)),
            },
            goal=FORMAL_GOAL,
            description=(
                "[CK-RESULT-VALID, CK-RESULT-LL] 主响应消费与 LL 移交两类终止路径；"
                "场景 S-RESULT-RESP-VALID / S-RESULT-LL-HANDOFF。"
            ),
        ),
        CoverPointDef(
            "ll_handoff",
            {
                **_bins(
                    "ll_valid_level1_clean",
                    "ll_handshake_counted",
                    "ll_no_resp_generated",
                    "ll_backpressure_hold",
                    "ll_direct_without_bitmap",
                    "ll_delayed_by_bitmap_check",
                    "ll_post_handshake_ready",
                    "non_ll_level2_or_3",
                    "non_ll_contains_fault",
                ),
                "ignored_na": Bin.ignore(Bin.values(NA)),
            },
            goal=FORMAL_GOAL,
            description=(
                "[CK-RESULT-LL] 层1无终止条件时 LL 有效与 vpn/s2xlate/source、禁用/使能"
                "位图判定延迟、仅双高握手计次、无主响应、背压保持与下一拍 req_ready；"
                "场景 S-RESULT-LL-HANDOFF。"
            ),
        ),
        CoverPointDef(
            "resp_completion",
            {
                **_bins(
                    "stage1_h_final_resp",
                    "stage1_gpa_oob_resp",
                    "nonhit_leaf_resp",
                    "nonhit_fault_resp",
                    "resp_idle_zero",
                    "resp_backpressure_hold",
                    "resp_consume_once",
                    "resp_post_consume_ready",
                    "resp_delayed_by_bitmap",
                    "resp_delayed_by_h",
                ),
                "ignored_na": Bin.ignore(Bin.values(NA)),
            },
            goal=FORMAL_GOAL,
            description=(
                "[CK-RESULT-VALID] 一级命中与非命中完成条件、空闲无有效、背压保持上下文、"
                "双高消费一次与下一拍才接受新请求；场景 S-RESULT-RESP-VALID。"
            ),
        ),
        CoverPointDef(
            "assemble_path",
            {
                **_bins(
                    "reuse_stage1_hit",
                    "reuse_hit_guest_fault_no_valid_pte",
                    "generate_normal",
                    "generate_hit_guest_fault_with_valid_pte",
                    "reuse_af_cleared",
                    "reuse_fields_preserved",
                ),
                "ignored_na": Bin.ignore(Bin.values(NA)),
            },
            goal=FORMAL_GOAL,
            description=(
                "[CK-RESULT-ASSEMBLE] 复用与生成路径条件、复用组字段保留与 AF 清零；"
                "场景 S-RESULT-ASSEMBLE-REUSE。"
            ),
        ),
        CoverPointDef(
            "assemble_fields",
            {
                **_bins(
                    "generate_tag_vpn_high",
                    "generate_pteidx_vpn_low3",
                    "generate_not_super_zero",
                    "pf_set",
                    "af_set",
                    "cf_set",
                    "af_suppressed_by_pf_or_guest",
                    "level_from_af_protect",
                    "level_from_guest",
                    "level_from_walk",
                    "no_pte_perm_zero_ppn_fallback",
                    "h_oob_tag_gpaddr_49_12",
                    "h_oob_clear_fields_gpf",
                    "h_keep_saved_fields",
                    "generate_asid_selected",
                    "generate_vmid_low14",
                    "no_h_requirement_success",
                ),
                "ignored_na": Bin.ignore(Bin.values(NA)),
            },
            goal=FORMAL_GOAL,
            description=(
                "[CK-RESULT-ASSEMBLE] 生成组 tag/索引/not_super、PF/AF/CF 优先级与层级"
                "选择、无 PTE 回退字段、H 越界覆盖、ASID/VMID 来源及无 H 需求路径；"
                "场景 S-RESULT-ASSEMBLE-GEN。"
            ),
        ),
    ),
    (
        CrossDef(
            "result_mode_x_terminal",
            ("result_mode", "result_terminal"),
            include=(
                ("mode0", "resp_complete"),
                ("mode1", "resp_complete"),
                ("mode2", "resp_complete"),
                ("mode3", "resp_complete"),
                ("mode0", "ll_handoff"),
                ("mode1", "ll_handoff"),
                ("mode3", "ll_handoff"),
            ),
            description=(
                "[CK-RESULT-VALID, CK-RESULT-LL] 翻译模式×交付终止路径交叉；四种模式均"
                "覆盖主响应，模式0/1/3 覆盖末级 LL 移交。"
            ),
        ),
    ),
    goal=FORMAL_GOAL,
    description=(
        "FG-RESULT 功能覆盖（FC-RESULT-LL / RESP-VALID / ASSEMBLE）：观察 LL 握手与字段、"
        "RESP 有效/握手/八槽字段与 h_resp 字段及 PERF 响应受阻事件。"
    ),
)


# ---------------------------------------------------------------------------
# FG-CONTROL：复位、刷新、回填与性能（FC-CTRL-RESET / FLUSH / CANCEL-EDGE /
# FILL / PERF）
# ---------------------------------------------------------------------------
PTW_CONTROL = CoverGroupDef(
    "ptw_control",
    (
        CoverPointDef(
            "cancel_kind",
            {
                **_bins(
                    "reset",
                    "sfence_valid",
                    "satp_changed",
                    "vsatp_changed",
                    "hgatp_changed",
                    "priv_virt_changed",
                    "combined_flush",
                    "non_cancel_pbmte_bitmap_change",
                ),
                "ignored_na": Bin.ignore(Bin.values(NA)),
            },
            goal=FORMAL_GOAL,
            description=(
                "[CK-CTRL-RESET, CK-CTRL-FLUSH] 异步复位、五类刷新与组合或及 PBMTE/位图"
                "控制非取消对照；场景 S-CTRL-RESET / S-CTRL-FLUSH。"
            ),
        ),
        CoverPointDef(
            "cancel_state",
            {
                **_bins(
                    "idle",
                    "checking_pmp",
                    "waiting_mem",
                    "waiting_h",
                    "waiting_bm",
                    "resp_backpressure",
                    "ll_waiting",
                ),
                "ignored_na": Bin.ignore(Bin.values(NA)),
            },
            goal=FORMAL_GOAL,
            description=(
                "[CK-CTRL-RESET, CK-CTRL-FLUSH] 空闲与在途检查/等待 MEM/H/BM/响应受阻/LL"
                "等待阶段的本地取消；场景 S-CTRL-RESET / S-CTRL-FLUSH。"
            ),
        ),
        CoverPointDef(
            "cancel_shape",
            {
                **_bins(
                    "req_ready_high",
                    "resp_valid_low",
                    "ll_valid_low",
                    "mem_req_valid_low",
                    "h_req_valid_low",
                    "bm_req_valid_low",
                    "bm_resp_ready_low",
                    "no_error_response_generated",
                    "no_auto_replay",
                    "post_cancel_new_request_accept",
                ),
                "ignored_na": Bin.ignore(Bin.values(NA)),
            },
            goal=FORMAL_GOAL,
            description=(
                "[CK-CTRL-RESET, CK-CTRL-FLUSH] 取消生效后输出形态（req_ready 与各请求/"
                "响应有效、BM 返回未就绪）、不另发错误包、不自动重放与后续新请求接受；"
                "场景 S-CTRL-RESET / S-CTRL-FLUSH。"
            ),
        ),
        CoverPointDef(
            "fill_observe",
            {
                **_bins(
                    "level_initial3_after_reset",
                    "level_decrement_on_walk",
                    "level_jump_sp_level",
                    "fill_vpn_normal",
                    "fill_vpn_stage1_unchanged",
                    "fill_s2xlate",
                    "fill_source",
                ),
                "ignored_na": Bin.ignore(Bin.values(NA)),
            },
            goal=FORMAL_GOAL,
            description=(
                "[CK-CTRL-FILL] io_refill_level 复位初值3、随遍历/跳转更新，FILL 的 "
                "vpn/s2xlate/source 跟随保存上下文；无独立有效位且无历史时不做比较；"
                "场景 S-CTRL-FILL。"
            ),
        ),
        CoverPointDef(
            "perf_events",
            {
                **_bins(
                    "perf0_req_accept",
                    "perf1_busy",
                    "perf2_idle",
                    "perf3_resp_backpressure",
                    "perf4_mem_req_accept",
                    "perf5_mem_inflight",
                    "perf6_mem_req_backpressure",
                ),
                "ignored_na": Bin.ignore(Bin.values(NA)),
            },
            goal=FORMAL_GOAL,
            description=(
                "[CK-CTRL-PERF] 七路 PERF 事件（入口双高、忙、空闲、响应受阻、读表双高、"
                "读表在途、读表请求受阻）两拍延迟对齐；场景 S-CTRL-PERF。"
            ),
        ),
        CoverPointDef(
            "perf_edge",
            {
                **_bins(
                    "inflight_record_set_on_accept",
                    "inflight_priority_over_same_cycle_return",
                    "inflight_clear_on_return_no_accept",
                    "flush_does_not_clear_inflight",
                    "two_cycle_delay_alignment",
                    "zero_extended_6bit",
                    "cross_flush_wait_return_alignment",
                ),
                "ignored_na": Bin.ignore(Bin.values(NA)),
            },
            goal=FORMAL_GOAL,
            description=(
                "[CK-CTRL-PERF] 在途记录置起/清除/同拍返回优先级、刷新不清记录、两拍延迟、"
                "零扩展6位与读等待跨刷新返回对齐；场景 S-CTRL-PERF。"
            ),
        ),
        CoverPointDef(
            "cancel_edge_diagnostic",
            {
                **_bins(
                    "refresh_same_cycle_resp_handshake_observed",
                    "refresh_same_cycle_ll_handshake_observed",
                    "late_return_after_cancel_observed",
                ),
                "ignored_na": Bin.ignore(Bin.values(NA)),
            },
            weight=0,
            description=(
                "[CK-CTRL-CANCEL-EDGE] 刷新沿同拍交付归属与取消后迟到返回隔离仅作现象"
                "观察；OPEN-CANCEL-1 未确认，weight=0 不计入达标。"
            ),
        ),
    ),
    (
        CrossDef(
            "cancel_kind_x_state",
            ("cancel_kind", "cancel_state"),
            include=(
                ("reset", "idle"),
                ("reset", "checking_pmp"),
                ("reset", "waiting_mem"),
                ("reset", "waiting_h"),
                ("reset", "waiting_bm"),
                ("reset", "resp_backpressure"),
                ("reset", "ll_waiting"),
                ("sfence_valid", "waiting_mem"),
                ("satp_changed", "waiting_mem"),
                ("vsatp_changed", "waiting_h"),
                ("hgatp_changed", "waiting_bm"),
                ("priv_virt_changed", "resp_backpressure"),
                ("sfence_valid", "ll_waiting"),
                ("combined_flush", "waiting_mem"),
            ),
            description=(
                "[CK-CTRL-RESET, CK-CTRL-FLUSH] 取消类型×在途等待阶段交叉：复位覆盖空闲与"
                "各等待/背压阶段，五类刷新各覆盖代表等待阶段；场景 S-CTRL-RESET / "
                "S-CTRL-FLUSH。"
            ),
        ),
    ),
    goal=FORMAL_GOAL,
    description=(
        "FG-CONTROL 功能覆盖（FC-CTRL-RESET / FLUSH / FILL / PERF）：观察取消输入与"
        "生效后各握手/有效电平、FILL 旁带与 PERF 0..6 两拍对齐。"
    ),
)


# ---------------------------------------------------------------------------
# FG-BOUNDARY：背压与进展边界（FC-WAIT-PROGRESS / RESULT-BACKPRESSURE）
# ---------------------------------------------------------------------------
PTW_BOUNDARY = CoverGroupDef(
    "ptw_boundary",
    (
        CoverPointDef(
            "wait_channel",
            {
                **_bins("req", "mem", "bm", "h", "ll", "resp"),
                "ignored_na": Bin.ignore(Bin.values(NA)),
            },
            goal=FORMAL_GOAL,
            description=(
                "[CK-WAIT-PROGRESS] REQ/MEM/BM/H/LL/RESP 各通道有效未就绪等待采样；"
                "场景 S-WAIT-SAFETY。"
            ),
        ),
        CoverPointDef(
            "wait_length",
            {
                **_bins("single_cycle", "multi_cycle"),
                "ignored_na": Bin.ignore(Bin.values(NA)),
            },
            goal=FORMAL_GOAL,
            description=(
                "[CK-WAIT-PROGRESS] 单拍与多拍等待长度；场景 S-WAIT-SAFETY。"
            ),
        ),
        CoverPointDef(
            "wait_mask",
            {
                **_bins(
                    "mask_remains_high",
                    "mask_deassert_restores",
                    "mask_assert_suppresses",
                ),
                "ignored_na": Bin.ignore(Bin.values(NA)),
            },
            goal=FORMAL_GOAL,
            description=(
                "[CK-WAIT-PROGRESS] 待读路径 io_mem_mask 保持、撤销与置位压低；"
                "场景 S-WALK-ADDR-PROTECT-MASK / S-WAIT-SAFETY。"
            ),
        ),
        CoverPointDef(
            "wait_safety",
            {
                **_bins(
                    "no_handshake_credit_during_wait",
                    "context_preserved_during_wait",
                    "single_delivery_after_resume",
                ),
                "ignored_na": Bin.ignore(Bin.values(NA)),
            },
            goal=FORMAL_GOAL,
            description=(
                "[CK-WAIT-PROGRESS] 等待不误计握手、上下文不丢失、恢复后完成一次交付"
                "（仅安全性部分）；场景 S-WAIT-SAFETY。"
            ),
        ),
        CoverPointDef(
            "wait_bound_diagnostic",
            {
                "sustained_backpressure_observed": Bin.values(
                    "sustained_backpressure_observed"
                ),
                "ignored_na": Bin.ignore(Bin.values(NA)),
            },
            weight=0,
            description=(
                "[CK-WAIT-PROGRESS] 持续不服务仅作观察；允许等待上界与完成义务"
                "（OPEN-ENV-3）未确认，weight=0 不计入达标。"
            ),
        ),
        CoverPointDef(
            "backpressure_diagnostic",
            {
                **_bins("external_input_held_observed", "external_input_changed_observed"),
                "ignored_na": Bin.ignore(Bin.values(NA)),
            },
            weight=0,
            description=(
                "[CK-RESULT-BACKPRESSURE] RESP/LL 背压期间外部 PTE/CSR 保持或变化仅作"
                "观察；OPEN-ENV-3 未确认，weight=0 不计入达标。"
            ),
        ),
    ),
    (
        CrossDef(
            "wait_channel_x_length",
            ("wait_channel", "wait_length"),
            description=(
                "[CK-WAIT-PROGRESS] 各等待通道×单拍/多拍等待长度交叉；"
                "场景 S-WAIT-SAFETY。"
            ),
        ),
    ),
    goal=FORMAL_GOAL,
    description=(
        "FG-BOUNDARY 功能覆盖（FC-WAIT-PROGRESS / RESULT-BACKPRESSURE）：在有效且未就绪"
        "或待读且掩码有效时逐拍观察各通道等待安全性；open 判据仅保留 weight=0 诊断点。"
    ),
)


COVERAGE_DEFS = {
    "ptw.accept": PTW_ACCEPT,
    "ptw.walk": PTW_WALK,
    "ptw.result": PTW_RESULT,
    "ptw.control": PTW_CONTROL,
    "ptw.boundary": PTW_BOUNDARY,
}

# 采样实例声明：每个正式覆盖组一个模块级规范实例，sample_* 直接在其上调用
# sample()，作为本工程声明的手工/回调采样入口；env 的 Monitor 在真实事务消费
# 路径按身份/事件快照调用这些入口（实际接线与命中留待环境与用例阶段核验）。
PTW_ACCEPT_GROUP = PTW_ACCEPT.instantiate("ptw.accept")
PTW_WALK_GROUP = PTW_WALK.instantiate("ptw.walk")
PTW_RESULT_GROUP = PTW_RESULT.instantiate("ptw.result")
PTW_CONTROL_GROUP = PTW_CONTROL.instantiate("ptw.control")
PTW_BOUNDARY_GROUP = PTW_BOUNDARY.instantiate("ptw.boundary")

PTW_COVERAGE_GROUPS = {
    "ptw.accept": PTW_ACCEPT_GROUP,
    "ptw.walk": PTW_WALK_GROUP,
    "ptw.result": PTW_RESULT_GROUP,
    "ptw.control": PTW_CONTROL_GROUP,
    "ptw.boundary": PTW_BOUNDARY_GROUP,
}

# 采样入口声明：组实例 -> (采样函数, 观察事件/采样来源)
SAMPLE_ENTRIES = {
    "ptw.accept": (
        "sample_accept",
        "REQ 双高握手沿、占用期 io_req_ready、RESP/LL 交付沿及请求/首个目标请求字段快照",
    ),
    "ptw.walk": (
        "sample_walk",
        "MEM/PMP/H/BM 请求与返回握手沿、PTE 数据解析、客体外响应故障字段快照",
    ),
    "ptw.result": (
        "sample_result",
        "LL 握手沿、RESP 有效/握手沿、八槽响应与 h_resp 字段快照",
    ),
    "ptw.control": (
        "sample_control",
        "复位/刷新生效沿、FILL 连续采样、PERF 0..6 两拍对齐快照",
    ),
    "ptw.boundary": (
        "sample_boundary",
        "各通道有效未就绪与掩码有效拍逐拍快照",
    ),
}


def instantiate_ptw_coverage(*, capture=True, run_id=None, run_metadata=None):
    """Instantiate one fresh collection of PTW functional coverage groups."""
    return {
        name: definition.instantiate(
            name,
            capture=capture,
            run_id=run_id,
            run_metadata=run_metadata,
        )
        for name, definition in COVERAGE_DEFS.items()
    }


def sample_accept(
    groups=None,
    *,
    req_accept_kind=NA,
    req_s2xlate_mode=NA_INT,
    mode_gate=NA,
    init_root_level=NA,
    init_jump=NA,
    stage1_slot=NA_INT,
    stage1_level=NA_INT,
    stage1_n=NA_INT,
    stage1_reuse=NA,
    jump_stage1_diagnostic=NA,
    metadata=None,
):
    """Sample FG-ACCEPT points observed at REQ accept / delivery events."""
    payload = {
        "req_accept_kind": req_accept_kind,
        "req_s2xlate_mode": req_s2xlate_mode,
        "mode_gate": mode_gate,
        "init_root_level": init_root_level,
        "init_jump": init_jump,
        "stage1_slot": stage1_slot,
        "stage1_level": stage1_level,
        "stage1_n": stage1_n,
        "stage1_reuse": stage1_reuse,
        "jump_stage1_diagnostic": jump_stage1_diagnostic,
    }
    if groups is None:
        return PTW_ACCEPT_GROUP.sample(payload, metadata=metadata, details=False)
    return groups["ptw.accept"].sample(payload, metadata=metadata, details=False)


def sample_walk(
    groups=None,
    *,
    walk_mode=NA,
    walk_level=NA,
    walk_addr_path=NA,
    walk_protect_mask=NA,
    target_return=NA,
    h_merge=NA,
    pte_parse_fault=NA,
    guest_fault=NA,
    bitmap_check=NA,
    jump_bm_diagnostic=NA,
    metadata=None,
):
    """Sample FG-WALK points observed at target handshakes and PTE parsing."""
    payload = {
        "walk_mode": walk_mode,
        "walk_level": walk_level,
        "walk_addr_path": walk_addr_path,
        "walk_protect_mask": walk_protect_mask,
        "target_return": target_return,
        "h_merge": h_merge,
        "pte_parse_fault": pte_parse_fault,
        "guest_fault": guest_fault,
        "bitmap_check": bitmap_check,
        "jump_bm_diagnostic": jump_bm_diagnostic,
    }
    if groups is None:
        return PTW_WALK_GROUP.sample(payload, metadata=metadata, details=False)
    return groups["ptw.walk"].sample(payload, metadata=metadata, details=False)


def sample_result(
    groups=None,
    *,
    result_mode=NA,
    result_terminal=NA,
    ll_handoff=NA,
    resp_completion=NA,
    assemble_path=NA,
    assemble_fields=NA,
    metadata=None,
):
    """Sample FG-RESULT points observed at LL/RESP handshakes."""
    payload = {
        "result_mode": result_mode,
        "result_terminal": result_terminal,
        "ll_handoff": ll_handoff,
        "resp_completion": resp_completion,
        "assemble_path": assemble_path,
        "assemble_fields": assemble_fields,
    }
    if groups is None:
        return PTW_RESULT_GROUP.sample(payload, metadata=metadata, details=False)
    return groups["ptw.result"].sample(payload, metadata=metadata, details=False)


def sample_control(
    groups=None,
    *,
    cancel_kind=NA,
    cancel_state=NA,
    cancel_shape=NA,
    fill_observe=NA,
    perf_events=NA,
    perf_edge=NA,
    cancel_edge_diagnostic=NA,
    metadata=None,
):
    """Sample FG-CONTROL points observed at cancel edges, FILL and PERF."""
    payload = {
        "cancel_kind": cancel_kind,
        "cancel_state": cancel_state,
        "cancel_shape": cancel_shape,
        "fill_observe": fill_observe,
        "perf_events": perf_events,
        "perf_edge": perf_edge,
        "cancel_edge_diagnostic": cancel_edge_diagnostic,
    }
    if groups is None:
        return PTW_CONTROL_GROUP.sample(payload, metadata=metadata, details=False)
    return groups["ptw.control"].sample(payload, metadata=metadata, details=False)


def sample_boundary(
    groups=None,
    *,
    wait_channel=NA,
    wait_length=NA,
    wait_mask=NA,
    wait_safety=NA,
    wait_bound_diagnostic=NA,
    backpressure_diagnostic=NA,
    metadata=None,
):
    """Sample FG-BOUNDARY wait/backpressure points on each observed wait cycle."""
    payload = {
        "wait_channel": wait_channel,
        "wait_length": wait_length,
        "wait_mask": wait_mask,
        "wait_safety": wait_safety,
        "wait_bound_diagnostic": wait_bound_diagnostic,
        "backpressure_diagnostic": backpressure_diagnostic,
    }
    if groups is None:
        return PTW_BOUNDARY_GROUP.sample(payload, metadata=metadata, details=False)
    return groups["ptw.boundary"].sample(payload, metadata=metadata, details=False)


SAMPLE_FUNCTIONS = {
    "ptw.accept": sample_accept,
    "ptw.walk": sample_walk,
    "ptw.result": sample_result,
    "ptw.control": sample_control,
    "ptw.boundary": sample_boundary,
}
