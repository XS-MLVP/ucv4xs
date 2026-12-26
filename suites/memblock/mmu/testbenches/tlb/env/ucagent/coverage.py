"""Functional coverage model for TLB.

Requirement / checkpoint / group / observation mapping:

- FG-API / FC-INPUT / CK-ENV -> ``tlb.query_interface``
  Observe ``io_requestor_0_req_valid`` history, post-reset warmup cycles and the
  two-cycle ``DelayN_5``/``DelayN_3`` config/sfence delay phase.
  Sampling entry: :meth:`TlbCoverage.sample_query_cycle`.
- FG-API / FC-INPUT / CK-PRE -> ``tlb.precheck``
  Observe the t+1 response precheck fields (``excp_0_pf/gpf/af_instr``,
  ``miss``, ``isForVSnonLeafPTE``, ``gpaddr_0``) and
  ``io_ptw_req_0_bits_s2xlate``.
  Sampling entry: :meth:`TlbCoverage.sample_precheck`.
- FG-CORE / FC-PAGE / CK-MAP -> ``tlb.lookup`` and ``tlb.fence``
  Observe the t+1 result bus (``paddr_0``/``gpaddr_0``/``pbmt_0``/
  ``excp_0_*``/``miss``/``isForVSnonLeafPTE``), match dimensions, and the
  delayed sfence/root-change/prefetch effects on later lookups.
  Sampling entries: :meth:`TlbCoverage.sample_lookup`,
  :meth:`TlbCoverage.sample_fence_event`.
- FG-CORE / FC-PAGE / CK-MISS -> ``tlb.walk``
  Observe t+1 ``io_ptw_req_0_valid/vpn/s2xlate/getGpa`` and the refill
  history that suppresses, matches or releases the pending GPA lookup.
  Sampling entry: :meth:`TlbCoverage.sample_walk_event`.
- FG-CORE / FC-PAGE / CK-CROSS -> ``tlb.cross``
  Observe same-cycle query+refill bypass priority and the write-table gating
  conditions and their re-query consequences.
  Sampling entry: :meth:`TlbCoverage.sample_cross_event`.
- FG-CORE / FC-PAGE / CK-PERF -> ``tlb.perf``
  Observe ``io_perf_0_value``/``io_perf_1_value`` bit0 two cycles later and the
  constant-zero high five bits.
  Sampling entry: :meth:`TlbCoverage.sample_perf_cycle`.
- FG-RECOVERY / FC-CANCEL / CK-KILL -> ``tlb.cancel``
  Observe the flush/reset cancellation edge, non-retroactive old output, and
  the recovered request after warmup.
  Sampling entry: :meth:`TlbCoverage.sample_cancel_event`.

CK-LEGAL / FC-LEGAL remains unlinked: its matrix units are ``gap`` pending
OPEN-LEGAL-01 and it has no ``planned`` unit, so no formal target is invented.

Definitions declare bins only; they do not claim any run-time hit.  Hits and
comparisons are verified later from the same-round functional coverage JSON
and real DUT runs.
"""

from toffee import Bin, CoverGroupDef, CoverPointDef, CrossDef, Iff

_QUERY_VALID = Iff.equals("response_valid", True)

QUERY_INTERFACE = CoverGroupDef(
    "tlb_query_interface",
    (
        CoverPointDef(
            "req_phase",
            {
                "idle": Bin.values("idle"),
                "single_valid": Bin.values("single_valid"),
                "back_to_back": Bin.values("back_to_back"),
            },
            description=(
                "[CK-ENV] FC-INPUT 每拍上升沿前采样 io_requestor_0_req_valid 与上一拍"
                "有效位，区分空闲拍、单拍有效与连续有效查询"
            ),
        ),
        CoverPointDef(
            "warmup_phase",
            {
                "warming": Bin.values("warming"),
                "warmed": Bin.values("warmed"),
            },
            description=(
                "[CK-ENV] FC-INPUT 复位释放后按 DelayN_5/DelayN_3 两级延迟计数，区分"
                "未暖机拍与配置/栅栏已装入已知值后的暖机后查询拍"
            ),
        ),
        CoverPointDef(
            "config_delay_phase",
            {
                "stable": Bin.values("stable"),
                "changing": Bin.values("changing"),
                "effective": Bin.values("effective"),
            },
            description=(
                "[CK-ENV] FC-INPUT 单字段 io_csr_*/io_sfence_* 变更经两级延迟作用于预检/"
                "判权，区分稳定、变更等待生效与变更后已生效拍"
            ),
        ),
    ),
    description=(
        "对应 FG-API / FC-INPUT / CK-ENV：观察 io_requestor_0_req_valid 历史、复位暖机"
        "与两级延迟配置状态；由 TlbCoverage.sample_query_cycle 采样。"
    ),
)

PRECHECK = CoverGroupDef(
    "tlb_precheck",
    (
        CoverPointDef(
            "translation_mode",
            {
                "bare": Bin.values("bare"),
                "sv39": Bin.values("sv39"),
                "sv48": Bin.values("sv48"),
                "vs": Bin.values("vs"),
                "g_only": Bin.values("g_only"),
                "two_stage": Bin.values("two_stage"),
            },
            iff=_QUERY_VALID,
            description=(
                "[CK-PRE] FC-INPUT t+1 拍预检：按 io_csr_*_mode/priv_virt 归类的禁译、"
                "主 Sv39、主 Sv48、VS、仅 G 与双阶段"
            ),
        ),
        CoverPointDef(
            "pre_exception",
            {
                "none": Bin.values("none"),
                "pf": Bin.values("pf"),
                "gpf": Bin.values("gpf"),
                "af": Bin.values("af"),
            },
            iff=_QUERY_VALID,
            description=(
                "[CK-PRE] FC-INPUT t+1 拍 resp 的 excp_0_pf_instr/gpf_instr/af_instr "
                "按优先级归类：无预检异常、PF、GPF 与 AF"
            ),
        ),
        CoverPointDef(
            "s2xlate",
            {
                "stage0": Bin.values(0),
                "stage1": Bin.values(1),
                "stage2": Bin.values(2),
                "stage3": Bin.values(3),
            },
            iff=_QUERY_VALID,
            description=(
                "[CK-PRE] FC-INPUT t+1 拍 io_ptw_req_0_bits_s2xlate 阶段码 0/1/2/3"
            ),
        ),
        CoverPointDef(
            "addr_ext_boundary",
            {
                "low": Bin.values("low"),
                "sign_extend_ok": Bin.values("sign_extend_ok"),
                "sign_extend_bad": Bin.values("sign_extend_bad"),
            },
            iff=_QUERY_VALID,
            description=(
                "[CK-PRE] FC-INPUT 查询 vaddr/fullva 跨位 38/47/50 符号或零扩展边界"
                "两侧：低位、合法扩展、违反扩展"
            ),
        ),
        CoverPointDef(
            "pre_override",
            {
                "none": Bin.values("none"),
                "miss_cleared": Bin.values("miss_cleared"),
                "gpa_forwarded": Bin.values("gpa_forwarded"),
                "perm_overridden": Bin.values("perm_overridden"),
            },
            iff=_QUERY_VALID,
            description=(
                "[CK-PRE] FC-INPUT 预检命中时 t+1 拍 miss/isForVSnonLeafPTE 清零、"
                "gpaddr_0 零扩展 fullva[50:0] 与覆盖权限异常的观察"
            ),
        ),
    ),
    (
        CrossDef(
            "mode_x_exception",
            ("translation_mode", "pre_exception"),
            include=(
                ("bare", "none"),
                ("bare", "af"),
                ("sv39", "none"),
                ("sv39", "pf"),
                ("sv48", "none"),
                ("sv48", "pf"),
                ("vs", "none"),
                ("vs", "pf"),
                ("g_only", "none"),
                ("g_only", "gpf"),
                ("two_stage", "none"),
                ("two_stage", "pf"),
                ("two_stage", "gpf"),
            ),
            description=(
                "[CK-PRE] FC-INPUT 翻译模式与可达预检异常结果域交叉；仅列规格可达组合，"
                "不要求不可达笛卡尔格。VS-only (s2xlate=1) 的 GPF 预检不可达："
                "TlbRequestPrepare.sv:49-53 仅当 s2xlate==2 才报 GPF，见 "
                "docs/reviews/TLB-stage-evidence.md#refine_tests"
            ),
        ),
    ),
    description=(
        "对应 FG-API / FC-INPUT / CK-PRE：观察 t+1 拍 io_requestor_0_resp_bits_excp_0_*/"
        "miss/isForVSnonLeafPTE/gpaddr_0 与 io_ptw_req_0_bits_s2xlate；由 "
        "TlbCoverage.sample_precheck 采样。"
    ),
)

LOOKUP = CoverGroupDef(
    "tlb_lookup",
    (
        CoverPointDef(
            "lookup_result",
            {
                "bypass_hit": Bin.values("bypass_hit"),
                "table_hit": Bin.values("table_hit"),
                "miss": Bin.values("miss"),
                "multi_reject": Bin.values("multi_reject"),
            },
            iff=_QUERY_VALID,
            description=(
                "[CK-MAP] FC-PAGE t+1 拍查表/旁路结果：同拍返回旁路命中优先于表命中、"
                "表命中、缺失与多命中拒绝"
            ),
        ),
        CoverPointDef(
            "entry_stage",
            {
                "stage0": Bin.values(0),
                "stage1": Bin.values(1),
                "stage2": Bin.values(2),
                "stage3": Bin.values(3),
            },
            iff=_QUERY_VALID,
            description=(
                "[CK-MAP] FC-PAGE 命中或返回表项的阶段码 0/1/2/3 及阶段匹配维度"
            ),
        ),
        CoverPointDef(
            "entry_level",
            {
                "level0": Bin.values(0),
                "level1": Bin.values(1),
                "level2": Bin.values(2),
                "level3": Bin.values(3),
            },
            iff=_QUERY_VALID,
            description=(
                "[CK-MAP] FC-PAGE 表项级别 0..3，逐级忽略低 0/9/18/27 位页内页号"
            ),
        ),
        CoverPointDef(
            "pbmt",
            {
                "pbmt0": Bin.values(0),
                "pbmt1": Bin.values(1),
                "pbmt2": Bin.values(2),
                "pbmt3": Bin.values(3),
            },
            iff=_QUERY_VALID,
            description=(
                "[CK-MAP] FC-PAGE t+1 拍 io_requestor_0_resp_bits_pbmt_0 取值 0..3，"
                "按阶段/双阶段选择与禁译清零"
            ),
        ),
        CoverPointDef(
            "permission_outcome",
            {
                "ok": Bin.values("ok"),
                "x_missing": Bin.values("x_missing"),
                "a_missing": Bin.values("a_missing"),
                "u_violation": Bin.values("u_violation"),
                "af": Bin.values("af"),
                "pf": Bin.values("pf"),
                "gpf": Bin.values("gpf"),
                "fake_pte": Bin.values("fake_pte"),
            },
            iff=_QUERY_VALID,
            description=(
                "[CK-MAP] FC-PAGE 取指权限与异常优先级结果域：X/A 缺失、用户页违规、"
                "AF/PF/GPF 与假 PTE 抑制"
            ),
        ),
        CoverPointDef(
            "match_dimension",
            {
                "not_applicable": Bin.values("not_applicable"),
                "stage_match": Bin.values("stage_match"),
                "stage_mismatch": Bin.values("stage_mismatch"),
                "asid_match": Bin.values("asid_match"),
                "asid_mismatch": Bin.values("asid_mismatch"),
                "vmid_match": Bin.values("vmid_match"),
                "vmid_mismatch": Bin.values("vmid_mismatch"),
                "subidx_valid": Bin.values("subidx_valid"),
                "subidx_invalid": Bin.values("subidx_invalid"),
                "n_form": Bin.values("n_form"),
                "non_n_form": Bin.values("non_n_form"),
                "replace_full": Bin.values("replace_full"),
            },
            iff=_QUERY_VALID,
            description=(
                "[CK-MAP] FC-PAGE 表项匹配维度正反两侧：阶段/ASID/VMID/子索引/N 形式/"
                "表满替换；旁路或预检拍记 not_applicable"
            ),
        ),
    ),
    description=(
        "对应 FG-CORE / FC-PAGE / CK-MAP：观察 t+1 拍 io_requestor_0_resp_bits_paddr_0/"
        "gpaddr_0/pbmt_0/excp_0_*/miss/isForVSnonLeafPTE 与匹配维度；由 "
        "TlbCoverage.sample_lookup 采样。"
    ),
)

FENCE = CoverGroupDef(
    "tlb_fence",
    (
        CoverPointDef(
            "fence_kind",
            {
                "none": Bin.values("none"),
                "g_all": Bin.values("g_all"),
                "g_vmid": Bin.values("g_vmid"),
                "vs_all": Bin.values("vs_all"),
                "vs_asid": Bin.values("vs_asid"),
                "normal_wide": Bin.values("normal_wide"),
                "normal_addr": Bin.values("normal_addr"),
                "normal_id": Bin.values("normal_id"),
                "changed_gate": Bin.values("changed_gate"),
            },
            description=(
                "[CK-MAP] FC-PAGE 延迟后的 G/VS/普通 sfence 作用域分支与三根 changed/"
                "virtChanged 门控观察"
            ),
        ),
        CoverPointDef(
            "prefetch_cleanup",
            {
                "none": Bin.values("none"),
                "enabled_cleared": Bin.values("enabled_cleared"),
                "disabled_kept": Bin.values("disabled_kept"),
            },
            description=(
                "[CK-MAP] FC-PAGE io_csr_pfRefresh_enable 与 flush 对 fromHwPrefetch PF "
                "项的清理/保留成对观察"
            ),
        ),
        CoverPointDef(
            "fence_recheck",
            {
                "not_applicable": Bin.values("not_applicable"),
                "invalidated": Bin.values("invalidated"),
                "retained": Bin.values("retained"),
            },
            description=(
                "[CK-MAP] FC-PAGE 栅栏/根变化后重查结果：匹配项失效、未匹配项保留与无栅栏"
                "控制观察"
            ),
        ),
    ),
    description=(
        "对应 FG-CORE / FC-PAGE / CK-MAP：观察延迟后的 io_sfence_*/io_csr_*changed/"
        "pfRefresh_enable 作用及后续重查命中结果；由 TlbCoverage.sample_fence_event 采样。"
    ),
)

WALK = CoverGroupDef(
    "tlb_walk",
    (
        CoverPointDef(
            "walk_event",
            {
                "cold_miss": Bin.values("cold_miss"),
                "pre_exception_miss": Bin.values("pre_exception_miss"),
                "g_only_miss": Bin.values("g_only_miss"),
                "get_gpa_request": Bin.values("get_gpa_request"),
                "other_key_suppressed": Bin.values("other_key_suppressed"),
                "same_key_refill": Bin.values("same_key_refill"),
                "dedup_current": Bin.values("dedup_current"),
                "dedup_prev": Bin.values("dedup_prev"),
                "near_no_suppress": Bin.values("near_no_suppress"),
            },
            description=(
                "[CK-MISS] FC-PAGE 公开缺失与遍历事件：冷页、预检异常内部缺失、仅 G、"
                "补址请求、异键等待、同键补齐、当前/前拍去重与近邻不抑制"
            ),
        ),
        CoverPointDef(
            "walk_valid",
            {
                "invalid": Bin.values(0),
                "valid": Bin.values(1),
            },
            description=(
                "[CK-MISS] FC-PAGE t+1 拍 io_ptw_req_0_valid 与内部缺失/取消门控"
            ),
        ),
        CoverPointDef(
            "get_gpa",
            {
                "normal": Bin.values(0),
                "get_gpa": Bin.values(1),
            },
            description=(
                "[CK-MISS] FC-PAGE io_ptw_req_0_bits_getGpa 补址标志 0/1"
            ),
        ),
        CoverPointDef(
            "refill_match",
            {
                "not_applicable": Bin.values("not_applicable"),
                "matched_saved": Bin.values("matched_saved"),
                "mismatched_rejected": Bin.values("mismatched_rejected"),
            },
            description=(
                "[CK-MISS] FC-PAGE 待补返回按阶段/标签/级别/N/子索引匹配保存与不匹配拒绝"
            ),
        ),
    ),
    description=(
        "对应 FG-CORE / FC-PAGE / CK-MISS：观察 t+1 拍 miss、io_ptw_req_0_valid/vpn/"
        "s2xlate/getGpa 与补址返回历史；由 TlbCoverage.sample_walk_event 采样。"
    ),
)

CROSS = CoverGroupDef(
    "tlb_cross",
    (
        CoverPointDef(
            "bypass_case",
            {
                "bypass_over_table": Bin.values("bypass_over_table"),
                "bypass_no_write_permit": Bin.values("bypass_no_write_permit"),
                "bypass_no_query_valid": Bin.values("bypass_no_query_valid"),
                "bypass_not_extended": Bin.values("bypass_not_extended"),
            },
            description=(
                "[CK-CROSS] FC-PAGE 同拍查询与返回旁路：旁路优先于表命中、不要求写表许可"
                "或查询有效、空拍不延长旁路"
            ),
        ),
        CoverPointDef(
            "write_gate",
            {
                "permitted": Bin.values("permitted"),
                "blocked_get_gpa": Bin.values("blocked_get_gpa"),
                "blocked_need_gpa": Bin.values("blocked_need_gpa"),
                "blocked_new_gpa": Bin.values("blocked_new_gpa"),
                "blocked_sfence": Bin.values("blocked_sfence"),
                "blocked_root_changed": Bin.values("blocked_root_changed"),
                "blocked_virt_changed": Bin.values("blocked_virt_changed"),
            },
            description=(
                "[CK-CROSS] FC-PAGE 普通写表门控：getGpa、need_gpa、待补新分配、sfence、"
                "根 changed 与 virtChanged 阻断及允许写表"
            ),
        ),
        CoverPointDef(
            "gate_recheck",
            {
                "not_applicable": Bin.values("not_applicable"),
                "written_hit": Bin.values("written_hit"),
                "blocked_miss": Bin.values("blocked_miss"),
            },
            description=(
                "[CK-CROSS] FC-PAGE 并发后补重查：写表成功命中或门控阻断后不命中"
            ),
        ),
    ),
    description=(
        "对应 FG-CORE / FC-PAGE / CK-CROSS：观察同拍查询与 refill 返回的旁路优先、"
        "写表门控及重查后果；由 TlbCoverage.sample_cross_event 采样。"
    ),
)

PERF = CoverGroupDef(
    "tlb_perf",
    (
        CoverPointDef(
            "perf0",
            {
                "zero": Bin.values(0),
                "one": Bin.values(1),
            },
            description=(
                "[CK-PERF] FC-PAGE io_perf_0_value[0] 两拍延迟：翻译使能×原始查询有效"
            ),
        ),
        CoverPointDef(
            "perf1",
            {
                "zero": Bin.values(0),
                "one": Bin.values(1),
            },
            description=(
                "[CK-PERF] FC-PAGE io_perf_1_value[0] 两拍延迟：当拍遍历有效"
            ),
        ),
        CoverPointDef(
            "perf0_pattern",
            {
                "zero": Bin.values("zero"),
                "single_pulse": Bin.values("single_pulse"),
                "continuous": Bin.values("continuous"),
            },
            description=(
                "[CK-PERF] FC-PAGE perf_0 序列形态：0、单拍脉冲与连续高电平"
            ),
        ),
        CoverPointDef(
            "perf1_pattern",
            {
                "zero": Bin.values("zero"),
                "single_pulse": Bin.values("single_pulse"),
                "continuous": Bin.values("continuous"),
            },
            description=(
                "[CK-PERF] FC-PAGE perf_1 序列形态：0、单拍脉冲与连续高电平"
            ),
        ),
        CoverPointDef(
            "perf_high_bits",
            {
                "zero": Bin.values(0),
            },
            description=(
                "[CK-PERF] FC-PAGE io_perf_0_value[5:1] 与 io_perf_1_value[5:1] 恒为 0"
                "（仅 bit0 有效）"
            ),
        ),
    ),
    (
        CrossDef(
            "perf0_x_perf1",
            ("perf0", "perf1"),
            include=(("zero", "zero"), ("one", "zero"), ("one", "one")),
            description=(
                "[CK-PERF] FC-PAGE 两路事件延迟两拍后的可达 0/1 组合；不按冲刷过滤的"
                "查询/遍历组合。zero×one 不可达：walk_valid 蕴含 translateEnable 与原始"
                "查询有效，故 perf_1=1 必有 perf_0=1（TLB.sv:251-256,494-495,739-742），"
                "见 docs/reviews/TLB-stage-evidence.md#refine_tests"
            ),
        ),
    ),
    description=(
        "对应 FG-CORE / FC-PAGE / CK-PERF：观察 io_perf_0_value/io_perf_1_value 的 bit0"
        "两拍延迟值与高 5 位；由 TlbCoverage.sample_perf_cycle 采样。"
    ),
)

CANCEL = CoverGroupDef(
    "tlb_cancel",
    (
        CoverPointDef(
            "cancel_source",
            {
                "flush_miss": Bin.values("flush_miss"),
                "flush_hit": Bin.values("flush_hit"),
                "flush_after_walk": Bin.values("flush_after_walk"),
                "reset": Bin.values("reset"),
                "reset_recover": Bin.values("reset_recover"),
                "flush_recover": Bin.values("flush_recover"),
            },
            description=(
                "[CK-KILL] FC-CANCEL 取消源与恢复：缺失/命中拍 flush、遍历后 flush、"
                "异步复位与恢复后新查询"
            ),
        ),
        CoverPointDef(
            "flush_effect",
            {
                "not_applicable": Bin.values("not_applicable"),
                "next_walk_suppressed": Bin.values("next_walk_suppressed"),
                "old_output_preserved": Bin.values("old_output_preserved"),
                "walk_not_retracted": Bin.values("walk_not_retracted"),
            },
            description=(
                "[CK-KILL] FC-CANCEL flush 边沿：t 拍 flush 则 t+1 walk 无效、不追溯 t 拍"
                "旧输出、已发出遍历不撤回"
            ),
        ),
        CoverPointDef(
            "reset_effect",
            {
                "not_applicable": Bin.values("not_applicable"),
                "walk_invalid": Bin.values("walk_invalid"),
                "bus_unwarmed_ignored": Bin.values("bus_unwarmed_ignored"),
                "recover_new_request": Bin.values("recover_new_request"),
            },
            description=(
                "[CK-KILL] FC-CANCEL 异步复位：walk 无效、未暖机总线不作完成依据、"
                "恢复后新冷页请求与预测一致"
            ),
        ),
    ),
    description=(
        "对应 FG-RECOVERY / FC-CANCEL / CK-KILL：观察 io_flushPipe_0/reset 取消边沿、"
        "t+1 walk 有效/键与恢复后新查询结果；由 TlbCoverage.sample_cancel_event 采样。"
    ),
)

COVERAGE_GROUPS = (
    QUERY_INTERFACE,
    PRECHECK,
    LOOKUP,
    FENCE,
    WALK,
    CROSS,
    PERF,
    CANCEL,
)


class TlbCoverage:
    """Per-run functional coverage instances and their single sampling entries.

    Instantiate once per real DUT test run so the same-round functional
    coverage JSON contains only groups sampled from that run.  Auxiliary
    self-check groups, if any, must be created with ``capture=False``.
    """

    def __init__(self, *, run_id=None, run_metadata=None, capture=True):
        self.query_interface = QUERY_INTERFACE.instantiate(
            "tlb.query_interface",
            run_id=run_id,
            run_metadata=run_metadata,
            capture=capture,
        )
        self.precheck = PRECHECK.instantiate(
            "tlb.precheck",
            run_id=run_id,
            run_metadata=run_metadata,
            capture=capture,
        )
        self.lookup = LOOKUP.instantiate(
            "tlb.lookup",
            run_id=run_id,
            run_metadata=run_metadata,
            capture=capture,
        )
        self.fence = FENCE.instantiate(
            "tlb.fence",
            run_id=run_id,
            run_metadata=run_metadata,
            capture=capture,
        )
        self.walk = WALK.instantiate(
            "tlb.walk",
            run_id=run_id,
            run_metadata=run_metadata,
            capture=capture,
        )
        self.cross = CROSS.instantiate(
            "tlb.cross",
            run_id=run_id,
            run_metadata=run_metadata,
            capture=capture,
        )
        self.perf = PERF.instantiate(
            "tlb.perf",
            run_id=run_id,
            run_metadata=run_metadata,
            capture=capture,
        )
        self.cancel = CANCEL.instantiate(
            "tlb.cancel",
            run_id=run_id,
            run_metadata=run_metadata,
            capture=capture,
        )
        self.groups = {
            "tlb.query_interface": self.query_interface,
            "tlb.precheck": self.precheck,
            "tlb.lookup": self.lookup,
            "tlb.fence": self.fence,
            "tlb.walk": self.walk,
            "tlb.cross": self.cross,
            "tlb.perf": self.perf,
            "tlb.cancel": self.cancel,
        }

    def sample_query_cycle(self, req_phase, warmup_phase, config_delay_phase):
        """Sample CK-ENV per-cycle query interface state."""
        return self.query_interface.sample(
            {
                "req_phase": req_phase,
                "warmup_phase": warmup_phase,
                "config_delay_phase": config_delay_phase,
            }
        )

    def sample_precheck(
        self,
        translation_mode,
        pre_exception,
        s2xlate,
        addr_ext_boundary,
        pre_override,
        *,
        response_valid=True,
    ):
        """Sample CK-PRE t+1 precheck snapshot of one valid query."""
        return self.precheck.sample(
            {
                "response_valid": response_valid,
                "translation_mode": translation_mode,
                "pre_exception": pre_exception,
                "s2xlate": s2xlate,
                "addr_ext_boundary": addr_ext_boundary,
                "pre_override": pre_override,
            }
        )

    def sample_lookup(
        self,
        lookup_result,
        entry_stage,
        entry_level,
        pbmt,
        permission_outcome,
        match_dimension,
        *,
        response_valid=True,
    ):
        """Sample CK-MAP t+1 lookup snapshot of one valid query."""
        return self.lookup.sample(
            {
                "response_valid": response_valid,
                "lookup_result": lookup_result,
                "entry_stage": entry_stage,
                "entry_level": entry_level,
                "pbmt": pbmt,
                "permission_outcome": permission_outcome,
                "match_dimension": match_dimension,
            }
        )

    def sample_fence_event(self, fence_kind, prefetch_cleanup, fence_recheck):
        """Sample CK-MAP delayed fence/root-change/prefetch effect."""
        return self.fence.sample(
            {
                "fence_kind": fence_kind,
                "prefetch_cleanup": prefetch_cleanup,
                "fence_recheck": fence_recheck,
            }
        )

    def sample_walk_event(
        self, walk_event, walk_valid, get_gpa, refill_match
    ):
        """Sample CK-MISS walk/refill event from the shared monitor path."""
        return self.walk.sample(
            {
                "walk_event": walk_event,
                "walk_valid": walk_valid,
                "get_gpa": get_gpa,
                "refill_match": refill_match,
            }
        )

    def sample_cross_event(self, bypass_case, write_gate, gate_recheck):
        """Sample CK-CROSS same-cycle query+refill event."""
        return self.cross.sample(
            {
                "bypass_case": bypass_case,
                "write_gate": write_gate,
                "gate_recheck": gate_recheck,
            }
        )

    def sample_perf_cycle(self, perf0, perf1, perf0_pattern, perf1_pattern, perf_high_bits):
        """Sample CK-PERF two-cycle-delayed event outputs for one cycle."""
        return self.perf.sample(
            {
                "perf0": perf0,
                "perf1": perf1,
                "perf0_pattern": perf0_pattern,
                "perf1_pattern": perf1_pattern,
                "perf_high_bits": perf_high_bits,
            }
        )

    def sample_cancel_event(self, cancel_source, flush_effect, reset_effect):
        """Sample CK-KILL flush/reset cancellation and recovery event."""
        return self.cancel.sample(
            {
                "cancel_source": cancel_source,
                "flush_effect": flush_effect,
                "reset_effect": reset_effect,
            }
        )
