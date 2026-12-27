"""Functional coverage model for llc/refill_unit (top: RefillUnit).

This module declares one formal Toffee cover group for each of the nine FG
behavior groups in ``ut_project/docs/spec/design/refill_unit.md`` and maps every
checkpoint (CK) with a ``planned`` cell in
``ut_project/docs/spec/verification/refill_unit.md`` to coverage points/crosses.

Association rule (guide_doc/ut_coverage.md): the literal description of every
cover point / cross starts with its ``[CK-...]`` checkpoint IDs.

Sampling contract
-----------------
The conditions below require independent transaction classification (hit/miss,
priority winner, cancel condition, issue eligibility, arbitration case).  They
are therefore sampled from the Monitor / independent checker through the single
transaction-consumption entry ``sample_observation`` declared in this file,
not by raw pin binding.  The entry calls each formal cover-group instance
explicitly so the sampling path and instance identities stay auditable; it is
not invoked at import time.

* ``observation(**overrides)`` builds a complete observation mapping with
  neutral defaults ("none" / 0 / -1) and applies the caller's overrides.
* ``sample_observation(obs)`` validates the mapping (missing or unknown keys are
  errors) and calls ``CoverGroup.sample`` on every formal cover group.
* ``sample_observations(iterable)`` is the batch form.  A monitor may emit one
  observation per classified event; several observations may be emitted for a
  single clock cycle (for example one per field-check class) and each call is
  counted independently.

Every value used by a bin below is reachable by a compliant DUT under the legal
stimulus defined in the verification spec.  Cycles that match no bin are not
errors and do not enter the denominator.

This stage declares definitions and the explicit transaction sampling entry
only.  It performs no sampling at import time and makes no claim that any bin
has been hit; actual invocation, wiring into the environment, and hit counts
remain to be verified in the environment and execution stages.
"""

from __future__ import annotations

from typing import Any, Iterable, Mapping

from toffee import Bin, CoverGroupDef, CoverPointDef, CrossDef

GOAL = 100.0


def _bins(*names: str) -> dict[str, Any]:
    return {name: Bin.values(name) for name in names}


def _index_bins(prefix: str) -> dict[str, Any]:
    return {f"{prefix}{i}": Bin.values(i) for i in range(16)}


# ---------------------------------------------------------------------------
# FG-ALLOC: CK-ALLOC-PLACE, CK-ALLOC-FIELDS, CK-ALLOC-OVERRIDE
# ---------------------------------------------------------------------------

FG_ALLOC_POINTS = (
    CoverPointDef(
        "alloc_place",
        _bins("empty", "low", "reuse", "full", "full_read"),
        goal=GOAL,
        description=(
            "[CK-ALLOC-PLACE] 分配尝试结果域：empty=空表落到索引 0；"
            "low=部分占用时落到从未分配过的最低空闲索引；"
            "reuse=释放后复用曾经分配过的索引；full=全满时忽略；"
            "full_read=全满且同拍读清一个有效索引时仍不分配 "
            "(S-ALLOC-PLACE-FREE / S-ALLOC-PLACE-FULL)"
        ),
    ),
    CoverPointDef(
        "alloc_index",
        _index_bins("idx_"),
        goal=GOAL,
        description=(
            "[CK-ALLOC-PLACE] 成功分配落入的缓冲索引，0..15 全部出现，"
            "覆盖空表、部分占用与释放后复用 (S-ALLOC-PLACE-FREE)"
        ),
    ),
    CoverPointDef(
        "alloc_full_read_cleared",
        {"cleared": Bin.values(1)},
        goal=GOAL,
        description=(
            "[CK-ALLOC-PLACE] 全满同拍读清时，下一次观察该索引 valid=0 且"
            "本拍未发生重分配 (S-ALLOC-PLACE-FULL)"
        ),
    ),
    CoverPointDef(
        "alloc_fields_info",
        {"checked": Bin.values(1)},
        goal=GOAL,
        description=(
            "[CK-ALLOC-FIELDS] 分配后下一拍 refillInfo 的 valid/set/tag/reqID "
            "已与分配快照比较 (S-ALLOC-FIELDS)"
        ),
    ),
    CoverPointDef(
        "alloc_fields_task",
        {"checked": Bin.values(1)},
        goal=GOAL,
        description=(
            "[CK-ALLOC-FIELDS] 发起时 io_task_bits_* 全部可导出字段已与分配"
            "快照逐字段比较 (S-ALLOC-FIELDS)"
        ),
    ),
    CoverPointDef(
        "alloc_fields_init",
        {"checked": Bin.values(1)},
        goal=GOAL,
        description=(
            "[CK-ALLOC-FIELDS] 分配清 state_s_refill/state_w_datRsp/beatValids "
            "的后果已通过分配后不合格、双拍后合格间接核对 (S-ALLOC-FIELDS)"
        ),
    ),
    CoverPointDef(
        "alloc_fields_data_keep",
        {"checked": Bin.values(1)},
        goal=GOAL,
        description=(
            "[CK-ALLOC-FIELDS] 复用索引时分配不清数据寄存器，旧数据仍可经读出"
            "观察并已比较 (S-ALLOC-FIELDS)"
        ),
    ),
    CoverPointDef(
        "alloc_bufid_check",
        _bins("same_as_index", "differs_from_input"),
        goal=GOAL,
        description=(
            "[CK-ALLOC-OVERRIDE] 发起输出 bufID 等于实际缓冲索引，覆盖"
            "输入 bufID 与索引相同及不同两类 (S-ALLOC-OVERRIDE)"
        ),
    ),
    CoverPointDef(
        "alloc_refilltask",
        _bins("first_alloc", "realloc"),
        goal=GOAL,
        description=(
            "[CK-ALLOC-OVERRIDE] 首次分配与再次分配后 task_refillTask=1 "
            "(S-ALLOC-OVERRIDE)"
        ),
    ),
    CoverPointDef(
        "alloc_srefill_reissue",
        {"reissued": Bin.values(1)},
        goal=GOAL,
        description=(
            "[CK-ALLOC-OVERRIDE] 分配清 state_s_refill 后同一索引再次进入仲裁"
            "并完成发起 (S-ALLOC-OVERRIDE)"
        ),
    ),
)

FG_ALLOC_CROSSES = (
    CrossDef(
        "alloc_place_x_index",
        ("alloc_place", "alloc_index"),
        include=(
            ("empty", "idx_0"),
            *tuple(("low", f"idx_{i}") for i in range(1, 16)),
            *tuple(("reuse", f"idx_{i}") for i in range(16)),
        ),
        description=(
            "[CK-ALLOC-PLACE] 最低空闲索引规则与复用历史：空表必落 0、"
            "未复用部分占用落非 0 索引、复用可落任意 0..15 索引 "
            "(S-ALLOC-PLACE-FREE)"
        ),
    ),
    CrossDef(
        "alloc_bufid_x_refilltask",
        ("alloc_bufid_check", "alloc_refilltask"),
        include=(
            ("same_as_index", "first_alloc"),
            ("differs_from_input", "first_alloc"),
            ("same_as_index", "realloc"),
            ("differs_from_input", "realloc"),
        ),
        description=(
            "[CK-ALLOC-OVERRIDE] 首次分配与再次分配下，输入 bufID 相同/不同"
            "两种情形都核对 refillTask=1 与 bufID=索引 (S-ALLOC-OVERRIDE)"
        ),
    ),
)

# ---------------------------------------------------------------------------
# FG-DATA: CK-DATA-RN, CK-DATA-SN, CK-DATA-BYPASS, CK-DATA-MISS,
#          CK-DATA-WRITE-FREE, CK-DATA-PRIO
# ---------------------------------------------------------------------------

FG_DATA_POINTS = (
    CoverPointDef(
        "rn_site",
        _bins("stash_hit", "nonstash_hit"),
        goal=GOAL,
        description=(
            "[CK-DATA-RN] io_respData 命中有效缓冲，覆盖 stash(chiOpcode==0x22)"
            " 与非 stash 两类 (S-DATA-RN)"
        ),
    ),
    CoverPointDef(
        "rn_beat",
        _bins("beat0", "beat1"),
        goal=GOAL,
        description=(
            "[CK-DATA-RN] dataID[1] 选择 beat0/beat1 (S-DATA-RN)"
        ),
    ),
    CoverPointDef(
        "rn_dataid0",
        _bins("zero", "one"),
        goal=GOAL,
        description=(
            "[CK-DATA-RN] dataID[0] 的 0/1 变化不影响 beat 选择 (S-DATA-RN)"
        ),
    ),
    CoverPointDef(
        "rn_opcode",
        _bins("op0", "op1"),
        goal=GOAL,
        description=(
            "[CK-DATA-RN] io_respData 的 opcode==1 与非 opcode==1 都捕获数据 "
            "(S-DATA-RN)"
        ),
    ),
    CoverPointDef(
        "rn_resp",
        _bins("zero", "nonzero"),
        goal=GOAL,
        description=(
            "[CK-DATA-RN] io_respData 的 resp=0 与非零两类 (S-DATA-RN)"
        ),
    ),
    CoverPointDef(
        "rn_iswrite",
        _bins("read", "write"),
        goal=GOAL,
        description=(
            "[CK-DATA-RN] 命中缓冲 isWrite=0 与 isWrite=1 两类 (S-DATA-RN)"
        ),
    ),
    CoverPointDef(
        "rn_stage",
        _bins(
            "pending_one_beat",
            "complete_ready",
            "write_free_release",
            "read_priority_release",
        ),
        goal=GOAL,
        description=(
            "[CK-DATA-RN] io_respData 命中后的完成/释放结果域：单拍未完成、"
            "两拍齐可发起、写成功释放、同拍读优先释放 (S-DATA-RN / "
            "S-DATA-WRITE-FREE-READ)"
        ),
    ),
    CoverPointDef(
        "sn_site",
        _bins("stash_hit", "nonstash_ignored"),
        goal=GOAL,
        description=(
            "[CK-DATA-SN] io_snRespData 对 stash 有效缓冲命中、对非 stash "
            "缓冲无副作用 (S-DATA-SN)"
        ),
    ),
    CoverPointDef(
        "sn_beat",
        _bins("beat0", "beat1"),
        goal=GOAL,
        description=(
            "[CK-DATA-SN] io_snRespData 按 dataID[1] 选择 beat0/beat1 "
            "(S-DATA-SN)"
        ),
    ),
    CoverPointDef(
        "sn_opcode",
        _bins("op0", "op1"),
        goal=GOAL,
        description=(
            "[CK-DATA-SN] io_snRespData 的 opcode==1 与非 opcode==1 都捕获数据 "
            "(S-DATA-SN)"
        ),
    ),
    CoverPointDef(
        "sn_resp",
        _bins("zero", "nonzero"),
        goal=GOAL,
        description=(
            "[CK-DATA-SN] io_snRespData 的 resp=0 与非零两类 (S-DATA-SN)"
        ),
    ),
    CoverPointDef(
        "sn_iswrite",
        _bins("read", "write"),
        goal=GOAL,
        description=(
            "[CK-DATA-SN] 命中 stash 缓冲 isWrite=0 与 isWrite=1 两类 "
            "(S-DATA-SN)"
        ),
    ),
    CoverPointDef(
        "sn_stage",
        _bins(
            "pending_one_beat",
            "complete_ready",
            "write_free_release",
            "read_priority_release",
        ),
        goal=GOAL,
        description=(
            "[CK-DATA-SN] io_snRespData 命中后的完成/释放结果域：单拍未完成、"
            "两拍齐可发起、写成功释放、同拍读优先释放 (S-DATA-SN)"
        ),
    ),
    CoverPointDef(
        "bypass_channel",
        _bins("only_ch0", "only_ch1", "both_same_txn", "both_diff_txn"),
        goal=GOAL,
        description=(
            "[CK-DATA-BYPASS] bypass 单通道 0/1、双通道同 txnID、双通道不同"
            " txnID 四类输入 (S-DATA-BYPASS)"
        ),
    ),
    CoverPointDef(
        "bypass_site",
        _bins("stash_hit", "nonstash_ignored", "nomatch"),
        goal=GOAL,
        description=(
            "[CK-DATA-BYPASS] bypass 命中 stash 缓冲、对非 stash 缓冲忽略、"
            "txnID 无匹配三类结果 (S-DATA-BYPASS / S-DATA-MISS)"
        ),
    ),
    CoverPointDef(
        "bypass_stage",
        _bins("one_beat_pending", "two_beats_complete"),
        goal=GOAL,
        description=(
            "[CK-DATA-BYPASS] bypass 单拍未完成与两拍齐完成两阶段 "
            "(S-DATA-BYPASS)"
        ),
    ),
    CoverPointDef(
        "bypass_resp_check",
        {"forced_zero_observed": Bin.values("forced_zero_observed")},
        goal=GOAL,
        description=(
            "[CK-DATA-BYPASS] 保持 valid 时观察到 bypass 命中后 task_resp=0 "
            "(S-DATA-BYPASS)"
        ),
    ),
    CoverPointDef(
        "bypass_norelease_check",
        {"valid_kept": Bin.values("valid_kept")},
        goal=GOAL,
        description=(
            "[CK-DATA-BYPASS] bypass 命中后缓冲 valid 保持 1，不触发写成功"
            "释放 (S-DATA-BYPASS)"
        ),
    ),
    CoverPointDef(
        "miss_kind",
        _bins(
            "rn_nomatch",
            "sn_nomatch",
            "bypass_nomatch",
            "sn_nonstash",
            "bypass_nonstash",
            "resp_opcode_non1",
        ),
        goal=GOAL,
        description=(
            "[CK-DATA-MISS] 未匹配或不被消费的响应类：rn/sn/bypass 无匹配、"
            "sn/bypass 作用于非 stash、opcode!=1 的纯 io_resp "
            "(S-DATA-MISS)"
        ),
    ),
    CoverPointDef(
        "miss_stable",
        {"stable_two_cycles": Bin.values("stable_two_cycles")},
        goal=GOAL,
        description=(
            "[CK-DATA-MISS] miss 后下一拍及随后两拍所有缓冲状态与字段保持"
            "不变 (S-DATA-MISS)"
        ),
    ),
    CoverPointDef(
        "wf_source",
        _bins("rn", "sn", "bypass", "read_same_cycle"),
        goal=GOAL,
        description=(
            "[CK-DATA-WRITE-FREE] 写成功/释放判定涉及的来源：rn、sn、bypass "
            "以及同拍读 (S-DATA-WRITE-FREE / S-DATA-WRITE-FREE-READ)"
        ),
    ),
    CoverPointDef(
        "wf_condition",
        _bins("write_resp0", "write_resp_nonzero", "read_only", "bypass_hit"),
        goal=GOAL,
        description=(
            "[CK-DATA-WRITE-FREE] isWrite=1/resp=0、isWrite=1/resp!=0、"
            "isWrite=0 与 bypass 命中四类条件 (S-DATA-WRITE-FREE)"
        ),
    ),
    CoverPointDef(
        "wf_outcome",
        _bins("released", "kept", "read_priority_released"),
        goal=GOAL,
        description=(
            "[CK-DATA-WRITE-FREE] 下一拍 valid 结果域：写成功释放、保持 valid、"
            "同拍读优先释放 (S-DATA-WRITE-FREE / S-DATA-WRITE-FREE-READ)"
        ),
    ),
    CoverPointDef(
        "prio_combo",
        _bins("rn_sn", "rn_bypass", "sn_bypass", "rn_sn_bypass"),
        goal=GOAL,
        description=(
            "[CK-DATA-PRIO] 同一缓冲同拍多响应源组合：rn+sn、rn+bypass、"
            "sn+bypass、rn+sn+bypass (S-DATA-PRIO)"
        ),
    ),
    CoverPointDef(
        "prio_winner",
        _bins("rn", "sn"),
        goal=GOAL,
        description=(
            "[CK-DATA-PRIO] 多源竞争获胜者：rn 高于 sn 高于 bypass "
            "(S-DATA-PRIO)"
        ),
    ),
    CoverPointDef(
        "prio_release",
        _bins("winner_released", "winner_kept"),
        goal=GOAL,
        description=(
            "[CK-DATA-PRIO] 获胜 rn/sn 源触发写成功释放与保持 valid 两类结果 "
            "(S-DATA-PRIO)"
        ),
    ),
    CoverPointDef(
        "prio_progress",
        _bins("completed_after_merge", "pending_after_merge"),
        goal=GOAL,
        description=(
            "[CK-DATA-PRIO] 合并既有 beat 后数据完成位：completed 与 pending "
            "(S-DATA-PRIO)"
        ),
    ),
)

FG_DATA_CROSSES = (
    CrossDef(
        "rn_beat_x_dataid0",
        ("rn_beat", "rn_dataid0"),
        include=(
            ("beat0", "zero"),
            ("beat0", "one"),
            ("beat1", "zero"),
            ("beat1", "one"),
        ),
        description=(
            "[CK-DATA-RN] dataID[1] 与 dataID[0] 的四类组合，确认仅 bit1 "
            "选拍 (S-DATA-RN)"
        ),
    ),
    CrossDef(
        "rn_write_x_resp",
        ("rn_iswrite", "rn_resp"),
        include=(
            ("write", "zero"),
            ("write", "nonzero"),
            ("read", "zero"),
            ("read", "nonzero"),
        ),
        description=(
            "[CK-DATA-RN, CK-DATA-WRITE-FREE] isWrite 与 resp 的四类组合，"
            "覆盖写成功释放与错误响应保留 (S-DATA-RN / S-DATA-WRITE-FREE)"
        ),
    ),
    CrossDef(
        "sn_site_x_beat",
        ("sn_site", "sn_beat"),
        include=(
            ("stash_hit", "beat0"),
            ("stash_hit", "beat1"),
            ("nonstash_ignored", "beat0"),
            ("nonstash_ignored", "beat1"),
        ),
        description=(
            "[CK-DATA-SN] stash 命中与识别非 stash 时两种 beat 输入都被覆盖 "
            "(S-DATA-SN)"
        ),
    ),
    CrossDef(
        "bypass_channel_x_site",
        ("bypass_channel", "bypass_site"),
        include=(
            ("only_ch0", "stash_hit"),
            ("only_ch1", "stash_hit"),
            ("both_same_txn", "stash_hit"),
            ("both_diff_txn", "stash_hit"),
            ("only_ch0", "nonstash_ignored"),
            ("only_ch1", "nomatch"),
        ),
        description=(
            "[CK-DATA-BYPASS] 通道/匹配规则与目标域交叉：单/双通道命中 stash、"
            "非 stash 忽略与无匹配 (S-DATA-BYPASS)"
        ),
    ),
    CrossDef(
        "wf_source_x_outcome",
        ("wf_source", "wf_outcome"),
        include=(
            ("rn", "released"),
            ("rn", "kept"),
            ("sn", "released"),
            ("sn", "kept"),
            ("bypass", "kept"),
            ("read_same_cycle", "read_priority_released"),
        ),
        description=(
            "[CK-DATA-WRITE-FREE] 释放来源与结果域交叉：rn/sn 释放与保持、"
            "bypass 保持、同拍读优先释放 (S-DATA-WRITE-FREE / "
            "S-DATA-WRITE-FREE-READ)"
        ),
    ),
    CrossDef(
        "prio_combo_x_winner",
        ("prio_combo", "prio_winner"),
        include=(
            ("rn_sn", "rn"),
            ("rn_bypass", "rn"),
            ("sn_bypass", "sn"),
            ("rn_sn_bypass", "rn"),
        ),
        description=(
            "[CK-DATA-PRIO] 各多源组合与获胜源的对应关系，反转优先级会改变"
            "命中 (S-DATA-PRIO)"
        ),
    ),
)

# ---------------------------------------------------------------------------
# FG-SNOOP: CK-SNOOP-UPD, CK-SNOOP-GATE
# ---------------------------------------------------------------------------

FG_SNOOP_POINTS = (
    CoverPointDef(
        "snoop_path",
        _bins(
            "resp_only",
            "respdata_only",
            "sndata_only",
            "resp_and_respdata",
        ),
        goal=GOAL,
        description=(
            "[CK-SNOOP-UPD] opcode==1 的 snoop 路径：纯 io_resp、io_respData、"
            "io_snRespData 与同 txnID 同拍 io_resp+io_respData "
            "(S-SNOOP-UPD-PATHS / S-SNOOP-UPD-PRIO)"
        ),
    ),
    CoverPointDef(
        "snoop_opcode",
        _bins("op0", "op1"),
        goal=GOAL,
        description=(
            "[CK-SNOOP-UPD] 仅 opcode==1 更新 snoop 位，opcode!=1 不更新 "
            "(S-SNOOP-UPD-PATHS)"
        ),
    ),
    CoverPointDef(
        "snoop_srcid",
        _bins("all_zero", "nonzero"),
        goal=GOAL,
        description=(
            "[CK-SNOOP-UPD] 参与 snoop 更新的 srcID 全零与非零两类，"
            "snpVec_new = old & (|srcID) (S-SNOOP-UPD-PATHS)"
        ),
    ),
    CoverPointDef(
        "snoop_snpvec",
        _bins("kept_1", "cleared_0"),
        goal=GOAL,
        description=(
            "[CK-SNOOP-UPD] 更新后 snpVec_0 结果域：保持 1（旧 1 且 srcID 非零）"
            "与清 0 (S-SNOOP-UPD-PATHS)"
        ),
    ),
    CoverPointDef(
        "snoop_wsnprsp",
        _bins("ready", "pending"),
        goal=GOAL,
        description=(
            "[CK-SNOOP-UPD] 更新后 state_w_snpRsp = ~newSnpVec，经 replSnp=1 "
            "合格性间接核对 ready(1) 与 pending(0) 两类 (S-SNOOP-UPD-PATHS)"
        ),
    ),
    CoverPointDef(
        "snoop_prio",
        _bins("combo_and_srcids", "rn_non1_blocks_sn1"),
        goal=GOAL,
        description=(
            "[CK-SNOOP-UPD] 同拍优先级：opcode==1 组合路径使用两路 srcID 与，"
            "rn 非 opcode==1 命中阻断同拍 sn opcode==1 snoop 分支 "
            "(S-SNOOP-UPD-PRIO)"
        ),
    ),
    CoverPointDef(
        "snoop_gate",
        _bins(
            "resp_wsnp0",
            "resp_wsnp1_ignored",
            "combo_wsnp0",
            "combo_wsnp1_ignored",
            "data_wsnp0",
            "data_wsnp1_applied",
        ),
        goal=GOAL,
        description=(
            "[CK-SNOOP-GATE] w_snpRsp 门控反例与不一致初值：纯 io_resp 与组合"
            "路径在 w_snpRsp=0/1 下生效/忽略，数据响应路径未显式门控 "
            "(S-SNOOP-GATE / S-SNOOP-GATE-INCONSISTENT)"
        ),
    ),
    CoverPointDef(
        "snoop_multi",
        _bins(
            "lowest_index_only",
            "broadcast_all_matching",
            "nonstash_skipped_sn",
        ),
        goal=GOAL,
        description=(
            "[CK-SNOOP-GATE] 多缓冲匹配：纯 io_resp 只选最低索引、数据响应广播"
            "所有匹配缓冲、snRespData 跳过非 stash (S-SNOOP-GATE / "
            "S-SNOOP-GATE-INCONSISTENT)"
        ),
    ),
)

FG_SNOOP_CROSSES = (
    CrossDef(
        "snoop_path_x_srcid",
        ("snoop_path", "snoop_srcid"),
        include=(
            ("resp_only", "all_zero"),
            ("resp_only", "nonzero"),
            ("respdata_only", "nonzero"),
            ("sndata_only", "nonzero"),
            ("resp_and_respdata", "nonzero"),
        ),
        description=(
            "[CK-SNOOP-UPD] 各 snoop 路径与 srcID 全零/非零交叉，确认路径结果"
            "由 srcID 判定 (S-SNOOP-UPD-PATHS)"
        ),
    ),
    CrossDef(
        "snoop_gate_x_path",
        ("snoop_gate", "snoop_path"),
        include=(
            ("resp_wsnp0", "resp_only"),
            ("resp_wsnp1_ignored", "resp_only"),
            ("combo_wsnp0", "resp_and_respdata"),
            ("combo_wsnp1_ignored", "resp_and_respdata"),
            ("data_wsnp0", "respdata_only"),
            ("data_wsnp0", "sndata_only"),
            ("data_wsnp1_applied", "respdata_only"),
        ),
        description=(
            "[CK-SNOOP-GATE] 门控状态与 snoop 路径交叉，覆盖门控生效、忽略及"
            "数据路径不一致初值 (S-SNOOP-GATE / S-SNOOP-GATE-INCONSISTENT)"
        ),
    ),
)

# ---------------------------------------------------------------------------
# FG-ISSUE: CK-ISSUE-ELIG, CK-ISSUE-ARB, CK-ISSUE-ONCE
# ---------------------------------------------------------------------------

FG_ISSUE_POINTS = (
    CoverPointDef(
        "elig_state",
        _bins(
            "no_valid",
            "data_incomplete",
            "already_srefill",
            "replsnp_wsnp0",
            "eligible_data_only",
            "eligible_replsnp_ready",
        ),
        goal=GOAL,
        description=(
            "[CK-ISSUE-ELIG] 发起资格控制组合：无有效缓冲、数据未完成、"
            "已发起(s_refill)、replSnp=1 且 w_snpRsp=0、普通合格、"
            "replSnp=1 且 snoop 完成合格 (S-ISSUE-ELIG)"
        ),
    ),
    CoverPointDef(
        "elig_task_valid",
        _bins("valid_selected", "invalid_quiet"),
        goal=GOAL,
        description=(
            "[CK-ISSUE-ELIG] io_task_valid 为资格或：存在合格缓冲时有效选中、"
            "无合格缓冲时静默 (S-ISSUE-ELIG)"
        ),
    ),
    CoverPointDef(
        "elig_empty_zero",
        {"empty_bits_zero": Bin.values(1)},
        goal=GOAL,
        description=(
            "[CK-ISSUE-ELIG] 无合格缓冲时 io_task_valid=0 且 io_task_bits_* "
            "全 0 (S-ISSUE-ELIG)"
        ),
    ),
    CoverPointDef(
        "arb_case",
        _bins(
            "single_eligible",
            "rr_intersect_selected",
            "fallback_lowest",
            "new_eligible_joined",
            "reselect_after_empty",
        ),
        goal=GOAL,
        description=(
            "[CK-ISSUE-ARB] 仲裁历史类：单合格、rrGrantMask∩pendingMask 选高"
            "位、回退最低合格、新合格加入、全空后再合格 (S-ISSUE-ARB-SEQ)"
        ),
    ),
    CoverPointDef(
        "arb_ready",
        _bins("ready0", "ready1"),
        goal=GOAL,
        description=(
            "[CK-ISSUE-ARB, CK-ISSUE-ONCE] io_task_ready 的 0/1 两类握手条件 "
            "(S-ISSUE-ARB-SEQ / S-ISSUE-ARB-READY0 / S-ISSUE-ONCE)"
        ),
    ),
    CoverPointDef(
        "arb_slot",
        _index_bins("slot_"),
        goal=GOAL,
        description=(
            "[CK-ISSUE-ARB] 被仲裁选中的缓冲槽位，0..15 全部出现过选中，"
            "覆盖 16 路输入 (S-ISSUE-ARB-SEQ)"
        ),
    ),
    CoverPointDef(
        "arb_refill_advance",
        _bins("mask_advances_on_ready0", "mask_advances_on_ready1"),
        goal=GOAL,
        description=(
            "[CK-ISSUE-ARB] io_out_ready 固定为 1：ready=0/1 时掩码都随每拍"
            "合格集合推进 (S-ISSUE-ARB-READY0 / S-ISSUE-ARB-SEQ)"
        ),
    ),
    CoverPointDef(
        "once_event",
        _bins(
            "handshake_single",
            "handshake_multi",
            "ready0_single_stable",
            "ready0_multi_select_change",
            "realloc_reissue",
        ),
        goal=GOAL,
        description=(
            "[CK-ISSUE-ONCE] 单/多缓冲握手、ready=0 单缓冲保持与多缓冲换选、"
            "重新分配后再次发起 (S-ISSUE-ONCE)"
        ),
    ),
    CoverPointDef(
        "once_outcome",
        _bins("no_repeat_until_realloc", "issue_count_checked"),
        goal=GOAL,
        description=(
            "[CK-ISSUE-ONCE] 握手后缓冲不再出现于 io_task_bits_bufID 直到重新"
            "分配，且发起次数与模型对账 (S-ISSUE-ONCE)"
        ),
    ),
)

FG_ISSUE_CROSSES = (
    CrossDef(
        "elig_state_x_task_valid",
        ("elig_state", "elig_task_valid"),
        include=(
            ("eligible_data_only", "valid_selected"),
            ("eligible_replsnp_ready", "valid_selected"),
            ("no_valid", "invalid_quiet"),
            ("data_incomplete", "invalid_quiet"),
            ("already_srefill", "invalid_quiet"),
            ("replsnp_wsnp0", "invalid_quiet"),
        ),
        description=(
            "[CK-ISSUE-ELIG] 资格条件与 io_task_valid 结果交叉，错误资格实现会"
            "改变对应组合 (S-ISSUE-ELIG)"
        ),
    ),
    CrossDef(
        "arb_case_x_ready",
        ("arb_case", "arb_ready"),
        include=(
            ("rr_intersect_selected", "ready1"),
            ("fallback_lowest", "ready1"),
            ("new_eligible_joined", "ready1"),
            ("reselect_after_empty", "ready1"),
            ("rr_intersect_selected", "ready0"),
            ("fallback_lowest", "ready0"),
        ),
        description=(
            "[CK-ISSUE-ARB] 仲裁选择类与 ready 交叉，覆盖反压时掩码仍推进的"
            "选择序列 (S-ISSUE-ARB-SEQ / S-ISSUE-ARB-READY0)"
        ),
    ),
)

# ---------------------------------------------------------------------------
# FG-READ: CK-READ-SELECT, CK-READ-IDLE
# ---------------------------------------------------------------------------

FG_READ_POINTS = (
    CoverPointDef(
        "read_kind",
        _bins("valid_slot", "invalid_slot"),
        goal=GOAL,
        description=(
            "[CK-READ-SELECT] io_read_valid 指向有效缓冲与无效缓冲两类，"
            "任意 4-bit id 都必须接受 (S-READ-SELECT-ALL)"
        ),
    ),
    CoverPointDef(
        "read_index",
        _index_bins("r_"),
        goal=GOAL,
        description=(
            "[CK-READ-SELECT] 读出索引 0..15 全部出现过，覆盖全部 4-bit "
            "io_read_bits_id (S-READ-SELECT-ALL)"
        ),
    ),
    CoverPointDef(
        "read_same_cycle",
        _bins("alloc_same_index", "resp_same_index"),
        goal=GOAL,
        description=(
            "[CK-READ-SELECT] 同拍读与分配/响应竞争：读与分配到同一无效索引、"
            "读与匹配响应到同一有效索引 (S-READ-SELECT-SAMECYCLE / S-SAME-READ)"
        ),
    ),
    CoverPointDef(
        "read_effect",
        _bins("valid_cleared", "data_retained"),
        goal=GOAL,
        description=(
            "[CK-READ-SELECT] 读释放有效缓冲(valid 清零)且数据寄存器保持，"
            "可经再次读确认 (S-READ-SELECT-ALL)"
        ),
    ),
    CoverPointDef(
        "idle_case",
        _bins(
            "reset_zero",
            "hold_last_index",
            "resp_update_follows",
            "invalid_slot_residual",
        ),
        goal=GOAL,
        description=(
            "[CK-READ-IDLE] 无新读时 ridReg 保持：复位后输出零、读后保持最后"
            "索引、目标缓冲被响应写入后输出跟随、无效缓冲输出残留数据 "
            "(S-READ-IDLE)"
        ),
    ),
)

FG_READ_CROSSES = (
    CrossDef(
        "read_kind_x_index",
        ("read_kind", "read_index"),
        include=(
            *tuple(("valid_slot", f"r_{i}") for i in range(16)),
            *tuple(("invalid_slot", f"r_{i}") for i in range(16)),
        ),
        description=(
            "[CK-READ-SELECT] 0..15 每个索引均被有效状态与无效状态各读一次，"
            "覆盖错误选通与读清理 (S-READ-SELECT-ALL)"
        ),
    ),
    CrossDef(
        "read_kind_x_same_cycle",
        ("read_kind", "read_same_cycle"),
        include=(
            ("valid_slot", "resp_same_index"),
            ("invalid_slot", "alloc_same_index"),
        ),
        description=(
            "[CK-READ-SELECT] 同拍读优先级组合：有效缓冲读+响应、无效缓冲读+"
            "分配 (S-READ-SELECT-SAMECYCLE / S-SAME-READ)"
        ),
    ),
)

# ---------------------------------------------------------------------------
# FG-CANCEL: CK-CANCEL-COND
# ---------------------------------------------------------------------------

FG_CANCEL_POINTS = (
    CoverPointDef(
        "cancel_case",
        _bins(
            "cancel_applied",
            "keep_stash",
            "keep_iswrite",
            "keep_beatvalid",
            "keep_wdatrsp",
        ),
        goal=GOAL,
        description=(
            "[CK-CANCEL-COND] 自主取消条件：满足全部条件时清 valid；"
            "stash、isWrite=1、beatValids!=0、w_datRsp=1 四类反例保持 valid "
            "(S-CANCEL-COND)"
        ),
    ),
    CoverPointDef(
        "cancel_same_cycle",
        _bins("cancel_alone", "cancel_with_rn", "cancel_with_sn"),
        goal=GOAL,
        description=(
            "[CK-CANCEL-COND] 取消与响应同拍：无事件取消、同拍 rn、同拍 sn "
            "(S-CANCEL-COND)"
        ),
    ),
    CoverPointDef(
        "cancel_effect",
        _bins("only_valid_cleared", "fields_retained"),
        goal=GOAL,
        description=(
            "[CK-CANCEL-COND] cancel 只清 valid，set/tag/reqID 与既有数据保持，"
            "同拍响应数据仍写入 (S-CANCEL-COND)"
        ),
    ),
)

FG_CANCEL_CROSSES = (
    CrossDef(
        "cancel_case_x_same_cycle",
        ("cancel_case", "cancel_same_cycle"),
        include=(
            ("cancel_applied", "cancel_alone"),
            ("cancel_applied", "cancel_with_rn"),
            ("cancel_applied", "cancel_with_sn"),
            ("keep_stash", "cancel_alone"),
            ("keep_iswrite", "cancel_alone"),
            ("keep_beatvalid", "cancel_alone"),
            ("keep_wdatrsp", "cancel_alone"),
        ),
        description=(
            "[CK-CANCEL-COND] 取消正例与四类反例、以及同拍响应分支的交叉；"
            "错误取消条件会改变对应组合 (S-CANCEL-COND)"
        ),
    ),
)

# ---------------------------------------------------------------------------
# FG-INFO: CK-INFO-FIELDS
# ---------------------------------------------------------------------------

FG_INFO_POINTS = (
    CoverPointDef(
        "info_event",
        _bins(
            "alloc_update",
            "release_hold",
            "read_hold",
            "cancel_hold",
            "reuse_update",
        ),
        goal=GOAL,
        description=(
            "[CK-INFO-FIELDS] 逐拍镜像事件：分配更新、写成功释放后字段保持、"
            "读释放后字段保持、取消后字段保持、复用更新 (S-INFO-FIELDS)"
        ),
    ),
    CoverPointDef(
        "info_slot",
        _index_bins("slot_"),
        goal=GOAL,
        description=(
            "[CK-INFO-FIELDS] 16 组 io_refillInfo_0..15 镜像索引全部被观察与"
            "比较 (S-INFO-FIELDS)"
        ),
    ),
    CoverPointDef(
        "info_field",
        _bins("valid", "set", "tag", "reqid"),
        goal=GOAL,
        description=(
            "[CK-INFO-FIELDS] 实际导出的四个字段 valid/set/tag/reqID 均被逐拍"
            "比较 (S-INFO-FIELDS)"
        ),
    ),
)

# ---------------------------------------------------------------------------
# FG-RESET: CK-RESET-STATE
# ---------------------------------------------------------------------------

FG_RESET_POINTS = (
    CoverPointDef(
        "reset_case",
        _bins("async_assert", "hold_suppressed", "release_first_alloc"),
        goal=GOAL,
        description=(
            "[CK-RESET-STATE] 边沿之间异步拉高复位、复位保持期间抑制输入写入、"
            "释放后首拍接受新分配 (S-RESET-ASYNC / S-RESET-RELEASE)"
        ),
    ),
    CoverPointDef(
        "reset_outputs_zero",
        _bins("task_zero", "refillinfo_zero", "data_zero", "arb_zero"),
        goal=GOAL,
        description=(
            "[CK-RESET-STATE] 复位后输出全零/空闲：io_task_valid/bits、16 组 "
            "refillInfo、io_data_data_* 与仲裁掩码清零 (S-RESET-ASYNC)"
        ),
    ),
    CoverPointDef(
        "reset_timing",
        _bins(
            "async_before_edge",
            "during_hold",
            "release_cycle1",
            "release_cycle2",
        ),
        goal=GOAL,
        description=(
            "[CK-RESET-STATE] 异步生效时序：拉高后不等时钟立即观察、保持期间"
            "逐拍、释放后前两个上升沿检查 (S-RESET-ASYNC / S-RESET-RELEASE)"
        ),
    ),
)

FG_RESET_CROSSES = (
    CrossDef(
        "reset_case_x_timing",
        ("reset_case", "reset_timing"),
        include=(
            ("async_assert", "async_before_edge"),
            ("hold_suppressed", "during_hold"),
            ("release_first_alloc", "release_cycle1"),
            ("release_first_alloc", "release_cycle2"),
        ),
        description=(
            "[CK-RESET-STATE] 复位阶段与观察时序交叉，区分同步/异步与首拍"
            "接受丢失 (S-RESET-ASYNC / S-RESET-RELEASE)"
        ),
    ),
)

# ---------------------------------------------------------------------------
# FG-CROSS: CK-SAME-CYCLE, CK-HOLD
# ---------------------------------------------------------------------------

FG_CROSS_POINTS = (
    CoverPointDef(
        "same_read_alloc",
        {"read_alloc_same_invalid": Bin.values("read_alloc_same_invalid")},
        goal=GOAL,
        description=(
            "[CK-SAME-CYCLE] 同拍 io_read_valid 与 io_alloc_valid 指向同一"
            "无效索引：字段加载被读压掉 valid，数据保持旧值 (S-SAME-READ)"
        ),
    ),
    CoverPointDef(
        "same_read_resp",
        _bins("read_rn", "read_sn", "read_bypass"),
        goal=GOAL,
        description=(
            "[CK-SAME-CYCLE] 同拍读与 rn/sn/bypass 响应指向同一有效索引，"
            "读优先清 valid/w_datRsp 但响应仍写数据 (S-SAME-READ / "
            "S-DATA-WRITE-FREE-READ)"
        ),
    ),
    CoverPointDef(
        "same_resp_prio",
        {"rn_sn_bypass_all": Bin.values("rn_sn_bypass_all")},
        goal=GOAL,
        description=(
            "[CK-SAME-CYCLE] 同拍 rn+sn+bypass 三源竞争按 rn>sn>bypass 选择 "
            "resp、数据与 beat (S-SAME-RESP)"
        ),
    ),
    CoverPointDef(
        "same_snoop_block",
        {"rn_non1_blocks_sn1": Bin.values("rn_non1_blocks_sn1")},
        goal=GOAL,
        description=(
            "[CK-SAME-CYCLE] 同拍 rn 非 opcode==1 命中阻断 sn opcode==1 的 "
            "snoop 分支 (S-SAME-RESP / S-SNOOP-UPD-PRIO)"
        ),
    ),
    CoverPointDef(
        "same_cancel_resp",
        _bins("cancel_with_rn", "cancel_with_sn"),
        goal=GOAL,
        description=(
            "[CK-SAME-CYCLE] 同拍满足 cancel 条件与 rn/sn 响应：valid 仍被取消，"
            "响应数据仍写入可读出 (S-SAME-RESP / S-CANCEL-COND)"
        ),
    ),
    CoverPointDef(
        "hold_case",
        _bins(
            "idle_two_cycles",
            "autonomous_cancel",
            "ready0_single_stable",
            "ready0_multi_changes",
        ),
        goal=GOAL,
        description=(
            "[CK-HOLD] 保持与自主取消：无事件两拍、cancel 条件停事件、"
            "ready=0 单缓冲稳定与多缓冲换选 (S-HOLD-IDLE / S-HOLD-READY0)"
        ),
    ),
    CoverPointDef(
        "hold_effect",
        _bins("state_kept", "cancel_only_valid"),
        goal=GOAL,
        description=(
            "[CK-HOLD] 无事件缓冲全部状态保持；cancel 只清 valid，"
            "多缓冲反压时缓冲状态仍保持 (S-HOLD-IDLE / S-HOLD-READY0)"
        ),
    ),
)

FG_CROSS_CROSSES = (
    CrossDef(
        "hold_case_x_effect",
        ("hold_case", "hold_effect"),
        include=(
            ("idle_two_cycles", "state_kept"),
            ("autonomous_cancel", "cancel_only_valid"),
            ("ready0_single_stable", "state_kept"),
            ("ready0_multi_changes", "state_kept"),
        ),
        description=(
            "[CK-HOLD] 保持场景与效果交叉，确认仲裁输出变化不被误判为状态"
            "变化 (S-HOLD-IDLE / S-HOLD-READY0)"
        ),
    ),
)

# ---------------------------------------------------------------------------
# Formal cover group definitions (one per design behavior group FG-*)
# ---------------------------------------------------------------------------

FG_ALLOC_DEF = CoverGroupDef(
    "FG-ALLOC",
    FG_ALLOC_POINTS,
    FG_ALLOC_CROSSES,
    goal=GOAL,
    description=(
        "设计行为组 FG-ALLOC：FC-ALLOC-PLACE / FC-ALLOC-FIELDS / "
        "FC-ALLOC-OVERRIDE。计数来源：Monitor 按独立模型分类的分配尝试、"
        "最低空闲索引结果、字段比较事件与再发起事件。"
    ),
)
FG_DATA_DEF = CoverGroupDef(
    "FG-DATA",
    FG_DATA_POINTS,
    FG_DATA_CROSSES,
    goal=GOAL,
    description=(
        "设计行为组 FG-DATA：FC-DATA-RN / FC-DATA-SN / FC-DATA-BYPASS / "
        "FC-DATA-MISS / FC-DATA-WRITE-FREE / FC-DATA-PRIO。计数来源："
        "Monitor 依据独立模型对每拍响应命中、优先级、完成与释放结果分类。"
    ),
)
FG_SNOOP_DEF = CoverGroupDef(
    "FG-SNOOP",
    FG_SNOOP_POINTS,
    FG_SNOOP_CROSSES,
    goal=GOAL,
    description=(
        "设计行为组 FG-SNOOP：FC-SNOOP-UPD / FC-SNOOP-GATE。计数来源："
        "Monitor 对 opcode==1 响应路径、srcID、snpVec/w_snpRsp 结果及"
        "多缓冲匹配的分类。"
    ),
)
FG_ISSUE_DEF = CoverGroupDef(
    "FG-ISSUE",
    FG_ISSUE_POINTS,
    FG_ISSUE_CROSSES,
    goal=GOAL,
    description=(
        "设计行为组 FG-ISSUE：FC-ISSUE-ELIG / FC-ISSUE-ARB / FC-ISSUE-ONCE。"
        "计数来源：Monitor 与独立仲裁模型对资格条件、选择槽位、ready 握手"
        "与再发起的分类。"
    ),
)
FG_READ_DEF = CoverGroupDef(
    "FG-READ",
    FG_READ_POINTS,
    FG_READ_CROSSES,
    goal=GOAL,
    description=(
        "设计行为组 FG-READ：FC-READ-SELECT / FC-READ-IDLE。计数来源："
        "Monitor 记录 io_read_valid/id、同拍事件、读后 valid 与数据输出变化。"
    ),
)
FG_CANCEL_DEF = CoverGroupDef(
    "FG-CANCEL",
    FG_CANCEL_POINTS,
    FG_CANCEL_CROSSES,
    goal=GOAL,
    description=(
        "设计行为组 FG-CANCEL：FC-CANCEL-COND。计数来源：Monitor 按独立模型"
        "分类 cancel 正例、四类反例与同拍响应。"
    ),
)
FG_INFO_DEF = CoverGroupDef(
    "FG-INFO",
    FG_INFO_POINTS,
    (),
    goal=GOAL,
    description=(
        "设计行为组 FG-INFO：FC-INFO-FIELDS。计数来源：Monitor 逐拍比较 16 组"
        " io_refillInfo 的 valid/set/tag/reqID 镜像与分配/释放/复用事件。"
    ),
)
FG_RESET_DEF = CoverGroupDef(
    "FG-RESET",
    FG_RESET_POINTS,
    FG_RESET_CROSSES,
    goal=GOAL,
    description=(
        "设计行为组 FG-RESET：FC-RESET-STATE。计数来源：Monitor 在异步断言、"
        "保持与释放窗口采样全部输出并比较零/空闲模型。"
    ),
)
FG_CROSS_DEF = CoverGroupDef(
    "FG-CROSS",
    FG_CROSS_POINTS,
    FG_CROSS_CROSSES,
    goal=GOAL,
    description=(
        "设计行为组 FG-CROSS：FC-SAME-CYCLE / FC-HOLD。计数来源：Monitor 对"
        "同拍多事件优先级、读优先与无事件保持的分类。"
    ),
)

COVERAGE_DEFINITIONS = (
    FG_ALLOC_DEF,
    FG_DATA_DEF,
    FG_SNOOP_DEF,
    FG_ISSUE_DEF,
    FG_READ_DEF,
    FG_CANCEL_DEF,
    FG_INFO_DEF,
    FG_RESET_DEF,
    FG_CROSS_DEF,
)

# Formal instances (capture=True so RunToffee reports them in functional JSON).
FG_ALLOC = FG_ALLOC_DEF.instantiate("refill_unit.fg_alloc", capture=True)
FG_DATA = FG_DATA_DEF.instantiate("refill_unit.fg_data", capture=True)
FG_SNOOP = FG_SNOOP_DEF.instantiate("refill_unit.fg_snoop", capture=True)
FG_ISSUE = FG_ISSUE_DEF.instantiate("refill_unit.fg_issue", capture=True)
FG_READ = FG_READ_DEF.instantiate("refill_unit.fg_read", capture=True)
FG_CANCEL = FG_CANCEL_DEF.instantiate("refill_unit.fg_cancel", capture=True)
FG_INFO = FG_INFO_DEF.instantiate("refill_unit.fg_info", capture=True)
FG_RESET = FG_RESET_DEF.instantiate("refill_unit.fg_reset", capture=True)
FG_CROSS = FG_CROSS_DEF.instantiate("refill_unit.fg_cross", capture=True)

FORMAL_GROUPS = (
    FG_ALLOC,
    FG_DATA,
    FG_SNOOP,
    FG_ISSUE,
    FG_READ,
    FG_CANCEL,
    FG_INFO,
    FG_RESET,
    FG_CROSS,
)

# ---------------------------------------------------------------------------
# Observation schema and sampling entry
# ---------------------------------------------------------------------------

_GROUP_FIELDS = (
    (
        FG_ALLOC,
        (
            "alloc_place",
            "alloc_index",
            "alloc_full_read_cleared",
            "alloc_fields_info",
            "alloc_fields_task",
            "alloc_fields_init",
            "alloc_fields_data_keep",
            "alloc_bufid_check",
            "alloc_refilltask",
            "alloc_srefill_reissue",
        ),
    ),
    (
        FG_DATA,
        (
            "rn_site",
            "rn_beat",
            "rn_dataid0",
            "rn_opcode",
            "rn_resp",
            "rn_iswrite",
            "rn_stage",
            "sn_site",
            "sn_beat",
            "sn_opcode",
            "sn_resp",
            "sn_iswrite",
            "sn_stage",
            "bypass_channel",
            "bypass_site",
            "bypass_stage",
            "bypass_resp_check",
            "bypass_norelease_check",
            "miss_kind",
            "miss_stable",
            "wf_source",
            "wf_condition",
            "wf_outcome",
            "prio_combo",
            "prio_winner",
            "prio_release",
            "prio_progress",
        ),
    ),
    (
        FG_SNOOP,
        (
            "snoop_path",
            "snoop_opcode",
            "snoop_srcid",
            "snoop_snpvec",
            "snoop_wsnprsp",
            "snoop_prio",
            "snoop_gate",
            "snoop_multi",
        ),
    ),
    (
        FG_ISSUE,
        (
            "elig_state",
            "elig_task_valid",
            "elig_empty_zero",
            "arb_case",
            "arb_ready",
            "arb_slot",
            "arb_refill_advance",
            "once_event",
            "once_outcome",
        ),
    ),
    (
        FG_READ,
        (
            "read_kind",
            "read_index",
            "read_same_cycle",
            "read_effect",
            "idle_case",
        ),
    ),
    (FG_CANCEL, ("cancel_case", "cancel_same_cycle", "cancel_effect")),
    (FG_INFO, ("info_event", "info_slot", "info_field")),
    (FG_RESET, ("reset_case", "reset_outputs_zero", "reset_timing")),
    (
        FG_CROSS,
        (
            "same_read_alloc",
            "same_read_resp",
            "same_resp_prio",
            "same_snoop_block",
            "same_cancel_resp",
            "hold_case",
            "hold_effect",
        ),
    ),
)

_INDEX_FIELDS = frozenset(
    ("alloc_index", "arb_slot", "read_index", "info_slot")
)
_FLAG_FIELDS = frozenset(
    (
        "alloc_full_read_cleared",
        "alloc_fields_info",
        "alloc_fields_task",
        "alloc_fields_init",
        "alloc_fields_data_keep",
        "alloc_srefill_reissue",
        "elig_empty_zero",
    )
)

DEFAULT_OBSERVATION: dict[str, Any] = {}
for _group, _fields in _GROUP_FIELDS:
    for _field in _fields:
        if _field in _INDEX_FIELDS:
            DEFAULT_OBSERVATION[_field] = -1
        elif _field in _FLAG_FIELDS:
            DEFAULT_OBSERVATION[_field] = 0
        else:
            DEFAULT_OBSERVATION[_field] = "none"


def empty_observation() -> dict[str, Any]:
    """Return a fresh observation mapping with neutral default values."""
    return dict(DEFAULT_OBSERVATION)


def observation(**overrides: Any) -> dict[str, Any]:
    """Return a complete observation mapping with validated overrides."""
    unknown = sorted(set(overrides) - set(DEFAULT_OBSERVATION))
    if unknown:
        raise KeyError(f"unknown coverage observation field(s): {unknown}")
    result = dict(DEFAULT_OBSERVATION)
    result.update(overrides)
    return result


def sample_observation(obs: Mapping[str, Any]) -> None:
    """Sample every formal cover group from one classified observation.

    ``obs`` must provide all fields declared in ``DEFAULT_OBSERVATION``.  It is
    normally created with :func:`observation` or :func:`empty_observation`.
    Call this from the single transaction-consumption path after the same
    snapshot has been compared; it is not an import-time or standalone probe.
    """
    missing = sorted(set(DEFAULT_OBSERVATION) - set(obs))
    if missing:
        raise KeyError(f"missing coverage observation field(s): {missing}")

    FG_ALLOC.sample(
        {
            "alloc_place": obs["alloc_place"],
            "alloc_index": obs["alloc_index"],
            "alloc_full_read_cleared": obs["alloc_full_read_cleared"],
            "alloc_fields_info": obs["alloc_fields_info"],
            "alloc_fields_task": obs["alloc_fields_task"],
            "alloc_fields_init": obs["alloc_fields_init"],
            "alloc_fields_data_keep": obs["alloc_fields_data_keep"],
            "alloc_bufid_check": obs["alloc_bufid_check"],
            "alloc_refilltask": obs["alloc_refilltask"],
            "alloc_srefill_reissue": obs["alloc_srefill_reissue"],
        },
        details=False,
    )
    FG_DATA.sample(
        {
            "rn_site": obs["rn_site"],
            "rn_beat": obs["rn_beat"],
            "rn_dataid0": obs["rn_dataid0"],
            "rn_opcode": obs["rn_opcode"],
            "rn_resp": obs["rn_resp"],
            "rn_iswrite": obs["rn_iswrite"],
            "rn_stage": obs["rn_stage"],
            "sn_site": obs["sn_site"],
            "sn_beat": obs["sn_beat"],
            "sn_opcode": obs["sn_opcode"],
            "sn_resp": obs["sn_resp"],
            "sn_iswrite": obs["sn_iswrite"],
            "sn_stage": obs["sn_stage"],
            "bypass_channel": obs["bypass_channel"],
            "bypass_site": obs["bypass_site"],
            "bypass_stage": obs["bypass_stage"],
            "bypass_resp_check": obs["bypass_resp_check"],
            "bypass_norelease_check": obs["bypass_norelease_check"],
            "miss_kind": obs["miss_kind"],
            "miss_stable": obs["miss_stable"],
            "wf_source": obs["wf_source"],
            "wf_condition": obs["wf_condition"],
            "wf_outcome": obs["wf_outcome"],
            "prio_combo": obs["prio_combo"],
            "prio_winner": obs["prio_winner"],
            "prio_release": obs["prio_release"],
            "prio_progress": obs["prio_progress"],
        },
        details=False,
    )
    FG_SNOOP.sample(
        {
            "snoop_path": obs["snoop_path"],
            "snoop_opcode": obs["snoop_opcode"],
            "snoop_srcid": obs["snoop_srcid"],
            "snoop_snpvec": obs["snoop_snpvec"],
            "snoop_wsnprsp": obs["snoop_wsnprsp"],
            "snoop_prio": obs["snoop_prio"],
            "snoop_gate": obs["snoop_gate"],
            "snoop_multi": obs["snoop_multi"],
        },
        details=False,
    )
    FG_ISSUE.sample(
        {
            "elig_state": obs["elig_state"],
            "elig_task_valid": obs["elig_task_valid"],
            "elig_empty_zero": obs["elig_empty_zero"],
            "arb_case": obs["arb_case"],
            "arb_ready": obs["arb_ready"],
            "arb_slot": obs["arb_slot"],
            "arb_refill_advance": obs["arb_refill_advance"],
            "once_event": obs["once_event"],
            "once_outcome": obs["once_outcome"],
        },
        details=False,
    )
    FG_READ.sample(
        {
            "read_kind": obs["read_kind"],
            "read_index": obs["read_index"],
            "read_same_cycle": obs["read_same_cycle"],
            "read_effect": obs["read_effect"],
            "idle_case": obs["idle_case"],
        },
        details=False,
    )
    FG_CANCEL.sample(
        {
            "cancel_case": obs["cancel_case"],
            "cancel_same_cycle": obs["cancel_same_cycle"],
            "cancel_effect": obs["cancel_effect"],
        },
        details=False,
    )
    FG_INFO.sample(
        {
            "info_event": obs["info_event"],
            "info_slot": obs["info_slot"],
            "info_field": obs["info_field"],
        },
        details=False,
    )
    FG_RESET.sample(
        {
            "reset_case": obs["reset_case"],
            "reset_outputs_zero": obs["reset_outputs_zero"],
            "reset_timing": obs["reset_timing"],
        },
        details=False,
    )
    FG_CROSS.sample(
        {
            "same_read_alloc": obs["same_read_alloc"],
            "same_read_resp": obs["same_read_resp"],
            "same_resp_prio": obs["same_resp_prio"],
            "same_snoop_block": obs["same_snoop_block"],
            "same_cancel_resp": obs["same_cancel_resp"],
            "hold_case": obs["hold_case"],
            "hold_effect": obs["hold_effect"],
        },
        details=False,
    )


def sample_observations(observations: Iterable[Mapping[str, Any]]) -> None:
    """Sample a sequence of classified observations."""
    for item in observations:
        sample_observation(item)


def formal_report() -> dict[str, Any]:
    """Return the per-group report objects keyed by formal instance name."""
    names = (
        "refill_unit.fg_alloc",
        "refill_unit.fg_data",
        "refill_unit.fg_snoop",
        "refill_unit.fg_issue",
        "refill_unit.fg_read",
        "refill_unit.fg_cancel",
        "refill_unit.fg_info",
        "refill_unit.fg_reset",
        "refill_unit.fg_cross",
    )
    return {name: group.report() for name, group in zip(names, FORMAL_GROUPS)}


# ---------------------------------------------------------------------------
# Traceability: CK (FG/FC) -> scenarios, planned matrix units, coverage items
# ---------------------------------------------------------------------------

EXPECTED_CHECKPOINTS = (
    "CK-ALLOC-PLACE",
    "CK-ALLOC-FIELDS",
    "CK-ALLOC-OVERRIDE",
    "CK-DATA-RN",
    "CK-DATA-SN",
    "CK-DATA-BYPASS",
    "CK-DATA-MISS",
    "CK-DATA-WRITE-FREE",
    "CK-DATA-PRIO",
    "CK-SNOOP-UPD",
    "CK-SNOOP-GATE",
    "CK-ISSUE-ELIG",
    "CK-ISSUE-ARB",
    "CK-ISSUE-ONCE",
    "CK-READ-SELECT",
    "CK-READ-IDLE",
    "CK-CANCEL-COND",
    "CK-INFO-FIELDS",
    "CK-RESET-STATE",
    "CK-SAME-CYCLE",
    "CK-HOLD",
)

EXPECTED_SCENARIOS = (
    "S-ALLOC-PLACE-FREE",
    "S-ALLOC-PLACE-FULL",
    "S-ALLOC-FIELDS",
    "S-ALLOC-OVERRIDE",
    "S-DATA-RN",
    "S-DATA-SN",
    "S-DATA-BYPASS",
    "S-DATA-MISS",
    "S-DATA-WRITE-FREE",
    "S-DATA-WRITE-FREE-READ",
    "S-DATA-PRIO",
    "S-SNOOP-UPD-PATHS",
    "S-SNOOP-UPD-PRIO",
    "S-SNOOP-GATE",
    "S-SNOOP-GATE-INCONSISTENT",
    "S-ISSUE-ELIG",
    "S-ISSUE-ARB-SEQ",
    "S-ISSUE-ARB-READY0",
    "S-ISSUE-ONCE",
    "S-READ-SELECT-ALL",
    "S-READ-SELECT-SAMECYCLE",
    "S-READ-IDLE",
    "S-CANCEL-COND",
    "S-INFO-FIELDS",
    "S-RESET-ASYNC",
    "S-RESET-RELEASE",
    "S-SAME-READ",
    "S-SAME-RESP",
    "S-HOLD-IDLE",
    "S-HOLD-READY0",
)

COVERAGE_TRACEABILITY: dict[str, dict[str, Any]] = {
    "CK-ALLOC-PLACE": {
        "group": "FG-ALLOC",
        "requirement": "FC-ALLOC-PLACE",
        "scenarios": ("S-ALLOC-PLACE-FREE", "S-ALLOC-PLACE-FULL"),
        "planned_cells": (
            "M-ALLOC-PLACE-EMPTY",
            "M-ALLOC-PLACE-LOW",
            "M-ALLOC-PLACE-REUSE",
            "M-ALLOC-PLACE-FULL",
            "M-ALLOC-PLACE-FULL-READ",
        ),
        "points": (
            "alloc_place",
            "alloc_index",
            "alloc_full_read_cleared",
        ),
        "crosses": ("alloc_place_x_index",),
    },
    "CK-ALLOC-FIELDS": {
        "group": "FG-ALLOC",
        "requirement": "FC-ALLOC-FIELDS",
        "scenarios": ("S-ALLOC-FIELDS",),
        "planned_cells": (
            "M-ALLOC-FIELDS-INFO",
            "M-ALLOC-FIELDS-TASK",
            "M-ALLOC-FIELDS-INIT",
            "M-ALLOC-FIELDS-DATA-KEEP",
        ),
        "points": (
            "alloc_fields_info",
            "alloc_fields_task",
            "alloc_fields_init",
            "alloc_fields_data_keep",
        ),
        "crosses": (),
    },
    "CK-ALLOC-OVERRIDE": {
        "group": "FG-ALLOC",
        "requirement": "FC-ALLOC-OVERRIDE",
        "scenarios": ("S-ALLOC-OVERRIDE",),
        "planned_cells": (
            "M-ALLOC-OVERRIDE-BUFID",
            "M-ALLOC-OVERRIDE-REFILLTASK",
            "M-ALLOC-OVERRIDE-SREFILL",
        ),
        "points": (
            "alloc_bufid_check",
            "alloc_refilltask",
            "alloc_srefill_reissue",
        ),
        "crosses": ("alloc_bufid_x_refilltask",),
    },
    "CK-DATA-RN": {
        "group": "FG-DATA",
        "requirement": "FC-DATA-RN",
        "scenarios": ("S-DATA-RN",),
        "planned_cells": (
            "M-DATA-RN-BEAT",
            "M-DATA-RN-COMPLETE",
            "M-DATA-RN-RESP",
            "M-DATA-RN-OPCODE",
            "M-DATA-RN-NONSTASH",
            "M-DATA-RN-RELEASE",
        ),
        "points": (
            "rn_site",
            "rn_beat",
            "rn_dataid0",
            "rn_opcode",
            "rn_resp",
            "rn_iswrite",
            "rn_stage",
        ),
        "crosses": ("rn_beat_x_dataid0", "rn_write_x_resp"),
    },
    "CK-DATA-SN": {
        "group": "FG-DATA",
        "requirement": "FC-DATA-SN",
        "scenarios": ("S-DATA-SN",),
        "planned_cells": (
            "M-DATA-SN-CAPTURE",
            "M-DATA-SN-NONSTASH",
            "M-DATA-SN-RELEASE",
        ),
        "points": (
            "sn_site",
            "sn_beat",
            "sn_opcode",
            "sn_resp",
            "sn_iswrite",
            "sn_stage",
        ),
        "crosses": ("sn_site_x_beat",),
    },
    "CK-DATA-BYPASS": {
        "group": "FG-DATA",
        "requirement": "FC-DATA-BYPASS",
        "scenarios": ("S-DATA-BYPASS",),
        "planned_cells": (
            "M-DATA-BYPASS-SINGLE0",
            "M-DATA-BYPASS-SINGLE1",
            "M-DATA-BYPASS-BOTH",
            "M-DATA-BYPASS-DIFFTXN",
            "M-DATA-BYPASS-RESP",
            "M-DATA-BYPASS-NORELEASE",
            "M-DATA-BYPASS-NONSTASH",
        ),
        "points": (
            "bypass_channel",
            "bypass_site",
            "bypass_stage",
            "bypass_resp_check",
            "bypass_norelease_check",
        ),
        "crosses": ("bypass_channel_x_site",),
    },
    "CK-DATA-MISS": {
        "group": "FG-DATA",
        "requirement": "FC-DATA-MISS",
        "scenarios": ("S-DATA-MISS",),
        "planned_cells": (
            "M-DATA-MISS-NOMATCH",
            "M-DATA-MISS-NONSTASH",
            "M-DATA-MISS-OPCODE",
            "M-DATA-MISS-STABLE",
        ),
        "points": ("miss_kind", "miss_stable"),
        "crosses": (),
    },
    "CK-DATA-WRITE-FREE": {
        "group": "FG-DATA",
        "requirement": "FC-DATA-WRITE-FREE",
        "scenarios": ("S-DATA-WRITE-FREE", "S-DATA-WRITE-FREE-READ"),
        "planned_cells": (
            "M-DATA-WF-RN-RELEASE",
            "M-DATA-WF-SN-RELEASE",
            "M-DATA-WF-KEEP",
            "M-DATA-WF-BYPASS",
            "M-DATA-WF-READ-PRIO",
        ),
        "points": ("wf_source", "wf_condition", "wf_outcome"),
        "crosses": ("wf_source_x_outcome", "rn_write_x_resp"),
    },
    "CK-DATA-PRIO": {
        "group": "FG-DATA",
        "requirement": "FC-DATA-PRIO",
        "scenarios": ("S-DATA-PRIO",),
        "planned_cells": (
            "M-DATA-PRIO-RNSN",
            "M-DATA-PRIO-RNBYP",
            "M-DATA-PRIO-SNBYP",
            "M-DATA-PRIO-ALL",
            "M-DATA-PRIO-RELEASE",
        ),
        "points": (
            "prio_combo",
            "prio_winner",
            "prio_release",
            "prio_progress",
        ),
        "crosses": ("prio_combo_x_winner",),
    },
    "CK-SNOOP-UPD": {
        "group": "FG-SNOOP",
        "requirement": "FC-SNOOP-UPD",
        "scenarios": ("S-SNOOP-UPD-PATHS", "S-SNOOP-UPD-PRIO"),
        "planned_cells": (
            "M-SNOOP-UPD-RESP",
            "M-SNOOP-UPD-RN",
            "M-SNOOP-UPD-SN",
            "M-SNOOP-UPD-OPCODE",
            "M-SNOOP-UPD-WSNPRSP",
            "M-SNOOP-UPD-COMBO",
            "M-SNOOP-UPD-BLOCK",
        ),
        "points": (
            "snoop_path",
            "snoop_opcode",
            "snoop_srcid",
            "snoop_snpvec",
            "snoop_wsnprsp",
            "snoop_prio",
        ),
        "crosses": ("snoop_path_x_srcid",),
    },
    "CK-SNOOP-GATE": {
        "group": "FG-SNOOP",
        "requirement": "FC-SNOOP-GATE",
        "scenarios": ("S-SNOOP-GATE", "S-SNOOP-GATE-INCONSISTENT"),
        "planned_cells": (
            "M-SNOOP-GATE-RESP",
            "M-SNOOP-GATE-COMBO",
            "M-SNOOP-GATE-LOWIDX",
            "M-SNOOP-GATE-DATA",
            "M-SNOOP-GATE-MULTI",
        ),
        "points": ("snoop_gate", "snoop_multi"),
        "crosses": ("snoop_gate_x_path",),
    },
    "CK-ISSUE-ELIG": {
        "group": "FG-ISSUE",
        "requirement": "FC-ISSUE-ELIG",
        "scenarios": ("S-ISSUE-ELIG",),
        "planned_cells": (
            "M-ISSUE-ELIG-NONE",
            "M-ISSUE-ELIG-COND",
            "M-ISSUE-ELIG-REPLSNP",
            "M-ISSUE-ELIG-SREFILL",
            "M-ISSUE-ELIG-COMB",
        ),
        "points": ("elig_state", "elig_task_valid", "elig_empty_zero"),
        "crosses": ("elig_state_x_task_valid",),
    },
    "CK-ISSUE-ARB": {
        "group": "FG-ISSUE",
        "requirement": "FC-ISSUE-ARB",
        "scenarios": ("S-ISSUE-ARB-SEQ", "S-ISSUE-ARB-READY0"),
        "planned_cells": (
            "M-ISSUE-ARB-SELECT",
            "M-ISSUE-ARB-MASK",
            "M-ISSUE-ARB-REFILL",
            "M-ISSUE-ARB-READY0",
        ),
        "points": (
            "arb_case",
            "arb_ready",
            "arb_slot",
            "arb_refill_advance",
        ),
        "crosses": ("arb_case_x_ready",),
    },
    "CK-ISSUE-ONCE": {
        "group": "FG-ISSUE",
        "requirement": "FC-ISSUE-ONCE",
        "scenarios": ("S-ISSUE-ONCE",),
        "planned_cells": (
            "M-ISSUE-ONCE-HANDSHAKE",
            "M-ISSUE-ONCE-READY0",
            "M-ISSUE-ONCE-REALLOC",
            "M-ISSUE-ONCE-COUNT",
        ),
        "points": ("once_event", "once_outcome"),
        "crosses": (),
    },
    "CK-READ-SELECT": {
        "group": "FG-READ",
        "requirement": "FC-READ-SELECT",
        "scenarios": ("S-READ-SELECT-ALL", "S-READ-SELECT-SAMECYCLE"),
        "planned_cells": (
            "M-READ-SELECT-ALLIDX",
            "M-READ-SELECT-VALID",
            "M-READ-SELECT-INVALID",
            "M-READ-SELECT-SAMECYCLE-ALLOC",
            "M-READ-SELECT-SAMECYCLE-RESP",
        ),
        "points": (
            "read_kind",
            "read_index",
            "read_same_cycle",
            "read_effect",
        ),
        "crosses": ("read_kind_x_index", "read_kind_x_same_cycle"),
    },
    "CK-READ-IDLE": {
        "group": "FG-READ",
        "requirement": "FC-READ-IDLE",
        "scenarios": ("S-READ-IDLE",),
        "planned_cells": (
            "M-READ-IDLE-RESET",
            "M-READ-IDLE-HOLD",
            "M-READ-IDLE-RESP-UPDATE",
            "M-READ-IDLE-INVALID",
        ),
        "points": ("idle_case",),
        "crosses": (),
    },
    "CK-CANCEL-COND": {
        "group": "FG-CANCEL",
        "requirement": "FC-CANCEL-COND",
        "scenarios": ("S-CANCEL-COND",),
        "planned_cells": (
            "M-CANCEL-COND-CANCEL",
            "M-CANCEL-COND-KEEP",
            "M-CANCEL-COND-FIELDS",
            "M-CANCEL-COND-SAMECYCLE",
        ),
        "points": ("cancel_case", "cancel_same_cycle", "cancel_effect"),
        "crosses": ("cancel_case_x_same_cycle",),
    },
    "CK-INFO-FIELDS": {
        "group": "FG-INFO",
        "requirement": "FC-INFO-FIELDS",
        "scenarios": ("S-INFO-FIELDS",),
        "planned_cells": (
            "M-INFO-FIELDS-MIRROR",
            "M-INFO-FIELDS-HOLD",
            "M-INFO-FIELDS-REUSE",
        ),
        "points": ("info_event", "info_slot", "info_field"),
        "crosses": (),
    },
    "CK-RESET-STATE": {
        "group": "FG-RESET",
        "requirement": "FC-RESET-STATE",
        "scenarios": ("S-RESET-ASYNC", "S-RESET-RELEASE"),
        "planned_cells": (
            "M-RESET-ASYNC",
            "M-RESET-HOLD",
            "M-RESET-RELEASE",
        ),
        "points": ("reset_case", "reset_outputs_zero", "reset_timing"),
        "crosses": ("reset_case_x_timing",),
    },
    "CK-SAME-CYCLE": {
        "group": "FG-CROSS",
        "requirement": "FC-SAME-CYCLE",
        "scenarios": ("S-SAME-READ", "S-SAME-RESP"),
        "planned_cells": (
            "M-SAME-READ-ALLOC",
            "M-SAME-READ-RESP",
            "M-SAME-RESP-PRIO",
            "M-SAME-SNOOP-BLOCK",
            "M-SAME-CANCEL-RESP",
        ),
        "points": (
            "same_read_alloc",
            "same_read_resp",
            "same_resp_prio",
            "same_snoop_block",
            "same_cancel_resp",
        ),
        "crosses": (),
    },
    "CK-HOLD": {
        "group": "FG-CROSS",
        "requirement": "FC-HOLD",
        "scenarios": ("S-HOLD-IDLE", "S-HOLD-READY0"),
        "planned_cells": (
            "M-HOLD-IDLE",
            "M-HOLD-CANCEL",
            "M-HOLD-READY0-MULTI",
            "M-HOLD-READY0-SINGLE",
        ),
        "points": ("hold_case", "hold_effect"),
        "crosses": ("hold_case_x_effect",),
    },
}

_GROUP_ITEMS = {
    "FG-ALLOC": {
        "points": tuple(point.name for point in FG_ALLOC_POINTS),
        "crosses": tuple(cross.name for cross in FG_ALLOC_CROSSES),
    },
    "FG-DATA": {
        "points": tuple(point.name for point in FG_DATA_POINTS),
        "crosses": tuple(cross.name for cross in FG_DATA_CROSSES),
    },
    "FG-SNOOP": {
        "points": tuple(point.name for point in FG_SNOOP_POINTS),
        "crosses": tuple(cross.name for cross in FG_SNOOP_CROSSES),
    },
    "FG-ISSUE": {
        "points": tuple(point.name for point in FG_ISSUE_POINTS),
        "crosses": tuple(cross.name for cross in FG_ISSUE_CROSSES),
    },
    "FG-READ": {
        "points": tuple(point.name for point in FG_READ_POINTS),
        "crosses": tuple(cross.name for cross in FG_READ_CROSSES),
    },
    "FG-CANCEL": {
        "points": tuple(point.name for point in FG_CANCEL_POINTS),
        "crosses": tuple(cross.name for cross in FG_CANCEL_CROSSES),
    },
    "FG-INFO": {
        "points": tuple(point.name for point in FG_INFO_POINTS),
        "crosses": (),
    },
    "FG-RESET": {
        "points": tuple(point.name for point in FG_RESET_POINTS),
        "crosses": tuple(cross.name for cross in FG_RESET_CROSSES),
    },
    "FG-CROSS": {
        "points": tuple(point.name for point in FG_CROSS_POINTS),
        "crosses": tuple(cross.name for cross in FG_CROSS_CROSSES),
    },
}


def verify_traceability() -> dict[str, int]:
    """Mechanical consistency check of CK/scenario/coverage-item mapping.

    This only proves the bookkeeping is complete and internally consistent; it
    does not prove the oracle, sampling or run results.
    """
    if set(COVERAGE_TRACEABILITY) != set(EXPECTED_CHECKPOINTS):
        missing = sorted(set(EXPECTED_CHECKPOINTS) - set(COVERAGE_TRACEABILITY))
        extra = sorted(set(COVERAGE_TRACEABILITY) - set(EXPECTED_CHECKPOINTS))
        raise ValueError(f"checkpoint mapping mismatch: missing={missing} extra={extra}")

    known_scenarios = set(EXPECTED_SCENARIOS)
    total_cells = 0
    for ck, entry in COVERAGE_TRACEABILITY.items():
        group = entry["group"]
        if group not in _GROUP_ITEMS:
            raise ValueError(f"{ck}: unknown behavior group {group}")
        unknown_scenarios = set(entry["scenarios"]) - known_scenarios
        if unknown_scenarios:
            raise ValueError(f"{ck}: unknown scenario(s) {sorted(unknown_scenarios)}")
        if not entry["points"] and not entry["crosses"]:
            raise ValueError(f"{ck}: no coverage item declared")
        unknown_points = set(entry["points"]) - set(_GROUP_ITEMS[group]["points"])
        if unknown_points:
            raise ValueError(f"{ck}: unknown point(s) {sorted(unknown_points)}")
        unknown_crosses = set(entry["crosses"]) - set(_GROUP_ITEMS[group]["crosses"])
        if unknown_crosses:
            raise ValueError(f"{ck}: unknown cross(es) {sorted(unknown_crosses)}")
        total_cells += len(entry["planned_cells"])

    if total_cells != 95:
        raise ValueError(f"expected 95 planned matrix cells, mapped {total_cells}")
    return {
        "groups": len(COVERAGE_DEFINITIONS),
        "checkpoints": len(COVERAGE_TRACEABILITY),
        "scenarios": len(EXPECTED_SCENARIOS),
        "planned_cells": total_cells,
        "points": sum(len(items["points"]) for items in _GROUP_ITEMS.values()),
        "crosses": sum(len(items["crosses"]) for items in _GROUP_ITEMS.values()),
    }
