"""Functional coverage model for llc/snoop_unit (top ``SnoopUnit``).

Requirements: ``ut_project/docs/spec/design/snoop_unit.md`` (FG-BYPASS, FG-BUFFER,
FG-DEP, FG-OUT, FG-RESET) and ``ut_project/docs/spec/verification/snoop_unit.md``
(FC-*, CK-*, S-*).  Policy: ``COVERAGE-POLICY.json`` - every positive-weight cover
group, cover point and cross has goal 100.

Sampling entry (declared here, wired by the environment/monitor in later stages)
-------------------------------------------------------------------------------
* ``instantiate_coverage()`` creates one formal instance per group (``capture=True``)
  under the stable instance names in ``COVERAGE_SPECS``.  The environment owns these
  instances for the whole run and registers the same objects with the run report.
* The single shared monitor/consumer path calls ``group.sample(snapshot)`` at each
  rising ``clock`` edge (and on asynchronous reset assertion) with an immutable
  snapshot dict of that cycle: raw port values (``io_*``, ``reset``) plus
  classifications derived from the independent buffer/dependency models, never from
  DUT internals.  Comparison and coverage read the same snapshot.
* The sample keys required by each group are listed in ``SAMPLE_FIELDS``; the bin
  definitions and ``description`` strings below are the hit conditions.  The formal
  groups are sampled manually from that shared snapshot path (no ``Execution``
  native binding), because each group mixes port snapshots with model-derived
  classifications.
* ``weight=0`` points are diagnostic distributions for open/inferred boundaries
  (FC-BUFFER-FULL overflow, FC-RESET cancel/in-reset bypass, constant-field
  violations); they are recorded but are not part of the 100% acceptance target.
* OBS-REPL (``replSnp`` has no output port): no bin can observe pass-through;
  scenario ``S-OUT-REPLSNP-OBS`` stays deferred/gap and is not modelled here.
"""

from toffee import Bin, CoverGroupDef, CoverPointDef, CrossDef, Iff


# FG-BYPASS -> FC-BYPASS -> CK-BYPASS
BYPASS_COVERAGE = CoverGroupDef(
    "bypass",
    (
        CoverPointDef(
            "bypass_route",
            {
                "bypass_handshake": Bin.values("bypass_handshake"),
                "bypass_backpressure_buffered": Bin.values("bypass_backpressure_buffered"),
                "blocked_by_ready": Bin.values("blocked_by_ready"),
                "blocked_by_dependency": Bin.values("blocked_by_dependency"),
                "idle": Bin.values("idle"),
            },
            description=(
                "[CK-BYPASS] 每上升沿输入请求路由类别（io_in_valid=0 记 idle）："
                "io_in_valid&canFlow&io_out_ready 同拍直通握手；"
                "io_in_valid&canFlow&~io_out_ready 直通背压写缓冲；"
                "io_in_valid&~canFlow&就绪项数>0 被缓冲就绪项阻挡；"
                "io_in_valid&~canFlow&就绪项数=0 被依赖匹配阻挡（FC-BYPASS；S-BYPASS-*）"
            ),
        ),
        CoverPointDef(
            "bypass_replsnp",
            {"replsnp0": Bin.values(0), "replsnp1": Bin.values(1)},
            iff=Iff.equals("io_in_valid", 1),
            description=(
                "[CK-BYPASS] 请求拍 io_in_bits_replSnp 实测值（0/1）；"
                "replSnp=0 与 replSnp=1 无匹配均须同拍直通（S-BYPASS-EMPTY-READY、S-BYPASS-NOMATCH-REPLSNP1）"
            ),
        ),
        CoverPointDef(
            "bypass_dep_match",
            {"none": Bin.values("none"), "matched": Bin.values("matched")},
            iff=Iff.equals("io_in_valid", 1),
            description=(
                "[CK-BYPASS, CK-DEP-MATCH] 请求拍按独立 respInfo 匹配模型得到的依赖判定（none/matched）"
            ),
        ),
    ),
    (
        CrossDef(
            "bypass_route_x_replsnp",
            ("bypass_route", "bypass_replsnp"),
            include=(
                ("bypass_handshake", "replsnp0"),
                ("bypass_handshake", "replsnp1"),
                ("bypass_backpressure_buffered", "replsnp0"),
            ),
            description=(
                "[CK-BYPASS] 直通握手（replSnp=0 与 replSnp=1 无匹配）及直通背压写缓冲的必测交叉"
            ),
        ),
    ),
    goal=100.0,
    description=(
        "FG-BYPASS / FC-BYPASS；采样：每上升沿 io_in_valid、io_in_bits_replSnp、"
        "io_out_ready、io_out_valid 与独立模型 canFlow/就绪项数/匹配判定（不读 DUT 内部）；"
        "覆盖 S-BYPASS-EMPTY-READY、S-BYPASS-NOMATCH-REPLSNP1、S-BYPASS-BACKPRESSURE-BUFFER、S-BYPASS-BLOCKED-BY-READY"
    ),
)


# FG-BUFFER -> FC-BUFFER-ALLOC -> CK-BUFFER-ALLOC
BUFFER_ALLOC_COVERAGE = CoverGroupDef(
    "buffer_alloc",
    (
        CoverPointDef(
            "alloc_action",
            {
                "accept_empty_slot": Bin.values("accept_empty_slot"),
                "accept_partial": Bin.values("accept_partial"),
                "accept_after_release": Bin.values("accept_after_release"),
                "waiting_write": Bin.values("waiting_write"),
            },
            iff=Iff.equals("io_in_valid", 1),
            description=(
                "[CK-BUFFER-ALLOC] io_in_valid=1 请求拍写缓冲类别：本地未满时写入最低空闲槽（原为空/原非空）、"
                "上一拍释放后有槽再写入、依赖匹配写入等待态；分类来自独立模型写前 occupancy/释放历史与依赖判定（FC-BUFFER-ALLOC；S-ALLOC-*）"
            ),
        ),
        CoverPointDef(
            "alloc_occupancy_before",
            {
                "empty": Bin.values(0),
                "one": Bin.values(1),
                "multi": Bin.range(2, 4),
                "many": Bin.range(5, 15),
            },
            iff=Iff.equals("io_in_valid", 1),
            description=(
                "[CK-BUFFER-ALLOC] 请求拍独立模型写前占用（0/1/2..4/5..15），覆盖 1/2/4/5 项规模边界"
            ),
        ),
    ),
    (
        CrossDef(
            "alloc_action_x_occupancy",
            ("alloc_action", "alloc_occupancy_before"),
            include=(
                ("accept_empty_slot", "empty"),
                ("waiting_write", "empty"),
                ("accept_partial", "one"),
                ("accept_partial", "multi"),
                ("accept_partial", "many"),
            ),
            description=(
                "[CK-BUFFER-ALLOC] 写缓冲类别与写前占用的必测交叉（空闲起步、等待写入、1/2..4/5..15 项占用）"
            ),
        ),
    ),
    goal=100.0,
    description=(
        "FG-BUFFER / FC-BUFFER-ALLOC；采样：每上升沿 io_in_valid、独立模型写前 occupancy/写前 valid 掩码、"
        "上一拍释放标志与依赖判定；覆盖 S-ALLOC-FIELD-HOLD、S-ALLOC-LOWEST-SLOT、S-ALLOC-DEP-WAITING"
    ),
)


# FG-BUFFER -> FC-BUFFER-ISSUE -> CK-BUFFER-ISSUE
BUFFER_ISSUE_COVERAGE = CoverGroupDef(
    "buffer_issue",
    (
        CoverPointDef(
            "issue_valid_ready",
            {
                "valid_ready0": Bin.values("valid_ready0"),
                "valid_ready1": Bin.values("valid_ready1"),
                "idle_ready0": Bin.values("idle_ready0"),
                "idle_ready1": Bin.values("idle_ready1"),
            },
            description=(
                "[CK-BUFFER-ISSUE, CK-OUT-HANDSHAKE] 每拍 io_out_valid×io_out_ready 组合："
                "io_out_valid 不依赖 ready，仅 valid&ready 上升沿计一次发出（背压与空闲窗口都应出现）"
            ),
        ),
        CoverPointDef(
            "issue_source",
            {"bypass": Bin.values("bypass"), "buffer": Bin.values("buffer")},
            iff=Iff.equals("io_out_valid", 1),
            description=(
                "[CK-BUFFER-ISSUE, CK-OUT-HANDSHAKE] io_out_valid=1 拍 payload 来源："
                "直通取 io_in / 轮询仲裁取被选缓冲槽（身份由独立模型比较）"
            ),
        ),
        CoverPointDef(
            "issue_ready_count",
            {
                "single": Bin.values(1),
                "few": Bin.range(2, 4),
                "many": Bin.range(5, 15),
                "all": Bin.values(16),
            },
            iff=Iff.equals("io_out_valid", 1),
            description=(
                "[CK-BUFFER-ISSUE] io_out_valid=1 拍独立模型就绪项数（1/2..4/5..15/16），覆盖 1/2/4/5/16 项规模"
            ),
        ),
        CoverPointDef(
            "issue_stall_phase",
            {
                "stall_first": Bin.values("stall_first"),
                "stall_continued": Bin.values("stall_continued"),
            },
            iff=Iff.equals("issue_source", "buffer"),
            description=(
                "[CK-BUFFER-ISSUE] 缓冲输出在 io_out_ready=0 下的保持：首个背压拍与持续背压拍"
                "（payload 水平保持由检查器逐拍比较；S-ISSUE-BACKPRESSURE）"
            ),
        ),
        CoverPointDef(
            "issue_ready_transition",
            {
                "resume_0_to_1": Bin.values("resume_0_to_1"),
                "enter_stall_1_to_0": Bin.values("enter_stall_1_to_0"),
            },
            iff=Iff.equals("io_out_valid", 1),
            description=(
                "[CK-BUFFER-ISSUE] 有效输出拍 io_out_ready 转换：背压恢复 0→1 与重新进入背压 1→0"
            ),
        ),
    ),
    (
        CrossDef(
            "issue_ready_count_x_valid_ready",
            ("issue_ready_count", "issue_valid_ready"),
            include=(
                ("single", "valid_ready1"),
                ("few", "valid_ready1"),
                ("many", "valid_ready1"),
                ("all", "valid_ready1"),
            ),
            description=(
                "[CK-BUFFER-ISSUE] 就绪项规模（1/2..4/5..15/16）与握手拍（valid&ready）的必测交叉"
            ),
        ),
    ),
    goal=100.0,
    description=(
        "FG-BUFFER / FC-BUFFER-ISSUE；采样：每上升沿 io_out_valid、io_out_ready、输出源分类、"
        "独立模型 ready_count 与上一拍状态（ready/valid/背压）；覆盖 S-ISSUE-RR-DRAIN、S-ISSUE-BACKPRESSURE"
    ),
)


# FG-BUFFER -> FC-BUFFER-FULL -> CK-BUFFER-FULL
BUFFER_FULL_COVERAGE = CoverGroupDef(
    "buffer_full",
    (
        CoverPointDef(
            "buffer_full_state",
            {
                "empty": Bin.values("empty"),
                "partial": Bin.values("partial"),
                "full_all_waiting": Bin.values("full_all_waiting"),
                "full_with_ready": Bin.values("full_with_ready"),
            },
            description=(
                "[CK-BUFFER-FULL] 独立模型缓冲状态：写入前 0 槽 / 1..15 槽 / 16 槽全等待（ready=0） / 16 槽含就绪项"
            ),
        ),
        CoverPointDef(
            "full_bypass_accept",
            {"bypass_when_full_waiting": Bin.values("bypass_when_full_waiting")},
            iff=Iff.equals("buffer_full_state", "full_all_waiting"),
            description=(
                "[CK-BUFFER-FULL] 16 槽全为等待项（仲裁无就绪输出）时，无依赖 io_in_valid 请求仍同拍直通握手"
                "（M-FULL-BYPASS-NOREADY；S-FULL-BYPASS-WHEN-FULL）"
            ),
        ),
        CoverPointDef(
            "full_overflow_diag",
            {
                "drop_17th_ready_exists": Bin.values("drop_17th_ready_exists"),
                "samecycle_release_reject": Bin.values("samecycle_release_reject"),
            },
            weight=0,
            description=(
                "[CK-BUFFER-FULL] 诊断（weight=0）：满缓冲有就绪项时第 17 个请求未出现，或满缓冲同拍释放时"
                "新请求仍被拒绝；FC-BUFFER-FULL 为 open，仅记录分布，不要求命中（M-FULL-DROP-OBS、M-FULL-SAMECYCLE-NOREUSE）"
            ),
        ),
    ),
    (),
    goal=100.0,
    description=(
        "FG-BUFFER / FC-BUFFER-FULL；采样：每上升沿 io_in_valid、io_out_ready、独立模型 occupancy/ready_count "
        "与直通/接受分类；覆盖 S-FULL-BYPASS-WHEN-FULL，诊断记录 S-FULL-DROP-17TH、S-FULL-SAMECYCLE-RELEASE"
    ),
)


# FG-BUFFER -> FC-CONCURRENCY -> CK-CONCURRENCY
CONCURRENCY_COVERAGE = CoverGroupDef(
    "concurrency",
    (
        CoverPointDef(
            "concurrent_event",
            {
                "issue_and_alloc": Bin.values("issue_and_alloc"),
                "issue_only": Bin.values("issue_only"),
                "alloc_only": Bin.values("alloc_only"),
                "neither": Bin.values("neither"),
            },
            description=(
                "[CK-CONCURRENCY] 每拍（io_out_valid&io_out_ready 握手）×（独立模型接受写缓冲）组合："
                "同拍发出旧项并入新项 / 仅发出 / 仅入缓冲 / 均无"
            ),
        ),
        CoverPointDef(
            "buffer_slot_state",
            {"has_free_slot": Bin.values("has_free_slot"), "full": Bin.values("full")},
            description="[CK-CONCURRENCY] 写前独立模型状态：存在空闲槽 vs 16 槽已满",
        ),
        CoverPointDef(
            "concurrent_new_item",
            {"deferred_to_later": Bin.values("deferred_to_later")},
            iff=Iff.equals("concurrent_event", "issue_and_alloc"),
            description=(
                "[CK-CONCURRENCY] 同拍发出旧项并写入新项时，新请求不经当拍直通（canFlow=0），"
                "在后续拍由仲裁发出且不覆盖旧项（S-CONC-ISSUE-ALLOC）"
            ),
        ),
    ),
    (
        CrossDef(
            "concurrent_event_x_slot_state",
            ("concurrent_event", "buffer_slot_state"),
            include=(
                ("issue_and_alloc", "has_free_slot"),
                ("issue_only", "has_free_slot"),
                ("issue_only", "full"),
                ("alloc_only", "has_free_slot"),
                ("neither", "has_free_slot"),
                ("neither", "full"),
            ),
            description=(
                "[CK-CONCURRENCY] 并发事件与写前槽状态的必测交叉（满缓冲同拍不复用由 open 的 CK-BUFFER-FULL 诊断承接）"
            ),
        ),
    ),
    goal=100.0,
    description=(
        "FG-BUFFER / FC-CONCURRENCY；采样：每上升沿 io_in_valid、io_out_valid&io_out_ready、"
        "独立模型 alloc/写前 occupancy 与直通分类；覆盖 S-CONC-ISSUE-ALLOC"
    ),
)


# FG-DEP -> FC-DEP-MATCH -> CK-DEP-MATCH
DEP_MATCH_COVERAGE = CoverGroupDef(
    "dep_match",
    (
        CoverPointDef(
            "dep_match_outcome",
            {
                "match_0x26": Bin.values("match_0x26"),
                "match_0x07": Bin.values("match_0x07"),
                "match_0x0c": Bin.values("match_0x0c"),
                "nomatch_replsnp0": Bin.values("nomatch_replsnp0"),
                "nomatch_slot_invalid": Bin.values("nomatch_slot_invalid"),
                "nomatch_tag": Bin.values("nomatch_tag"),
                "nomatch_set": Bin.values("nomatch_set"),
                "nomatch_opcode": Bin.values("nomatch_opcode"),
                "nomatch_wcompack": Bin.values("nomatch_wcompack"),
            },
            iff=Iff.equals("io_in_valid", 1),
            description=(
                "[CK-DEP-MATCH] io_in_valid=1 请求拍按独立匹配模型分类：opcode 0x26/0x7/0xC 命中，"
                "以及逐项否定边界 replSnp=0 / 槽 invalid / tag 不等 / set 不等 / opcode 不在集合 / w_compack=1；"
                "无法唯一归因的采样记 unclassified 不计入（S-DEP-MATCH-POS、S-DEP-MATCH-NEG）"
            ),
        ),
        CoverPointDef(
            "dep_match_multi",
            {"single_match": Bin.values("single_match"), "multiple_match": Bin.values("multiple_match")},
            iff=Iff.equals("io_in_valid", 1),
            description=(
                "[CK-DEP-MATCH] 命中 respInfo 槽数量类别：单槽命中与多槽同时命中"
                "（waitID 取最低索引匹配槽 reqID，S-DEP-MATCH-POS、S-DEP-MATCH-MULTI）"
            ),
        ),
    ),
    (),
    goal=100.0,
    description=(
        "FG-DEP / FC-DEP-MATCH；采样：每上升沿 io_in_valid、io_in_bits_replSnp、io_in_bits_tag/set 与 "
        "16 个 io_respInfo 槽（valid/tag/set/opcode/w_compack）经独立匹配模型分类；覆盖 S-DEP-MATCH-*"
    ),
)


# FG-DEP -> FC-DEP-ACK -> CK-DEP-ACK
DEP_ACK_COVERAGE = CoverGroupDef(
    "dep_ack",
    (
        CoverPointDef(
            "ack_class",
            {
                "unlock_single": Bin.values("unlock_single"),
                "unlock_multi_lowest": Bin.values("unlock_multi_lowest"),
                "no_ack": Bin.values("no_ack"),
                "opcode_mismatch": Bin.values("opcode_mismatch"),
                "txnid_mismatch": Bin.values("txnid_mismatch"),
                "samecycle_new_write_only": Bin.values("samecycle_new_write_only"),
            },
            description=(
                "[CK-DEP-ACK] 每拍 io_ack 与独立模型等待项集合交互分类：匹配单等待项解锁 / "
                "同 waitID 多项同拍仅最低索引解锁 / ack_valid=0 / opcode≠0x2 / txnID 不匹配 / "
                "仅同拍新写入槽带该 waitID（写前 valid 不含新槽，不解锁）；"
                "S-DEP-ACK-MATCH、S-DEP-ACK-NEG、S-DEP-ACK-MULTI、S-DEP-ACK-SAMECYCLE-WRITE"
            ),
        ),
        CoverPointDef(
            "ack_waiter_count",
            {
                "zero": Bin.values(0),
                "one": Bin.values(1),
                "multiple": Bin.range(2, 16),
            },
            description=(
                "[CK-DEP-ACK] 独立模型当前等待项（valid&~ready）数量（0/1/2..16）；"
                "存在等待项且无匹配 ack 时保持不发出"
            ),
        ),
    ),
    (),
    goal=100.0,
    description=(
        "FG-DEP / FC-DEP-ACK；采样：每上升沿 io_ack_valid/opcode/txnID、io_in_valid 写入与独立模型"
        "写前等待项集合（waitID/索引）；覆盖 S-DEP-ACK-*"
    ),
)


# FG-OUT -> FC-OUT-HANDSHAKE -> CK-OUT-HANDSHAKE
OUT_HANDSHAKE_COVERAGE = CoverGroupDef(
    "out_handshake",
    (
        CoverPointDef(
            "out_valid_ready",
            {
                "valid_ready0": Bin.values("valid_ready0"),
                "valid_ready1": Bin.values("valid_ready1"),
                "idle_ready0": Bin.values("idle_ready0"),
                "idle_ready1": Bin.values("idle_ready1"),
            },
            description=(
                "[CK-OUT-HANDSHAKE] 每拍 io_out_valid×io_out_ready 组合：io_out_valid 不依赖 io_out_ready；"
                "仅在 valid&ready 上升沿计一次发出"
            ),
        ),
        CoverPointDef(
            "out_source",
            {"bypass": Bin.values("bypass"), "buffer": Bin.values("buffer")},
            iff=Iff.equals("io_out_valid", 1),
            description=(
                "[CK-OUT-HANDSHAKE] io_out_valid=1 拍 payload 来源：直通取 io_in / 缓冲取被选槽"
                "（由独立模型与实测输出身份判定；S-OUT-HANDSHAKE）"
            ),
        ),
        CoverPointDef(
            "out_const_fields",
            {"zero_fwd_one_dnsd": Bin.values("zero_fwd_one_dnsd")},
            iff=Iff.equals("out_valid_ready", "valid_ready1"),
            description=(
                "[CK-OUT-HANDSHAKE] 握手拍常量字段：fwdNID=0、fwdTxnID=0、doNotGoToSD=1（直通与有效缓冲槽；"
                "OBS-FWD/OBS-DNSD 语义仍为 inferred，S-OUT-CONST-FIELDS）"
            ),
        ),
        CoverPointDef(
            "out_const_violation",
            {
                "fwd_nonzero": Bin.values("fwd_nonzero"),
                "dnsd_zero": Bin.values("dnsd_zero"),
            },
            weight=0,
            description=(
                "[CK-OUT-HANDSHAKE] 诊断（weight=0）：握手拍 fwdNID/fwdTxnID≠0 或 doNotGoToSD=0 的分布，"
                "由比较器判错"
            ),
        ),
    ),
    (
        CrossDef(
            "out_source_x_valid_ready",
            ("out_source", "out_valid_ready"),
            include=(
                ("bypass", "valid_ready1"),
                ("bypass", "valid_ready0"),
                ("buffer", "valid_ready1"),
                ("buffer", "valid_ready0"),
            ),
            description=(
                "[CK-OUT-HANDSHAKE] 直通/缓冲两种来源在握手拍与背压保持拍（valid&~ready）的必测交叉"
            ),
        ),
    ),
    goal=100.0,
    description=(
        "FG-OUT / FC-OUT-HANDSHAKE；采样：每上升沿 io_out_valid、io_out_ready 与 io_out_bits_* 全字段"
        "（set/bank/tag/snpVec_0/txnID/fwdNID/fwdTxnID/chiOpcode/retToSrc/doNotGoToSD）及独立模型来源分类；"
        "覆盖 S-OUT-HANDSHAKE、S-OUT-CONST-FIELDS（S-OUT-REPLSNP-OBS 因无导出端口保留 gap）"
    ),
)


# FG-RESET -> FC-RESET -> CK-RESET
RESET_COVERAGE = CoverGroupDef(
    "reset",
    (
        CoverPointDef(
            "reset_phase",
            {
                "in_reset": Bin.values("in_reset"),
                "post_reset_empty": Bin.values("post_reset_empty"),
                "post_reset_active": Bin.values("post_reset_active"),
            },
            description=(
                "[CK-RESET] 复位阶段：reset=1 断言（上升沿或异步断言事件）/ 释放后独立模型缓冲为空 / "
                "释放后有在途缓冲项"
            ),
        ),
        CoverPointDef(
            "post_reset_outcome",
            {
                "bypass_handshake": Bin.values("bypass_handshake"),
                "buffer_accepted": Bin.values("buffer_accepted"),
            },
            iff=Iff.equals("reset_phase", "post_reset_empty"),
            description=(
                "[CK-RESET] 复位释放后空状态下的正常工作：无依赖请求同拍直通握手 / 背压请求写入最低空闲槽"
                "（M-RESET-POST-EMPTY；S-RESET-POST-EMPTY）"
            ),
        ),
        CoverPointDef(
            "reset_diag",
            {
                "inflight_cancel": Bin.values("inflight_cancel"),
                "in_reset_bypass_valid": Bin.values("in_reset_bypass_valid"),
            },
            weight=0,
            description=(
                "[CK-RESET] 诊断（weight=0）：复位断言时有在途项被取消 / 复位期间组合直通 io_out_valid 仍为 1；"
                "FC-RESET 为 inferred/open，仅记录观察，不判 PASS（S-RESET-CANCEL、S-RESET-BYPASS-DURING）"
            ),
        ),
    ),
    (),
    goal=100.0,
    description=(
        "FG-RESET / FC-RESET；采样：每上升沿（及异步复位断言事件）reset、io_in_valid、io_out_ready、"
        "io_out_valid 与独立模型 occupancy；覆盖 S-RESET-POST-EMPTY，诊断记录 S-RESET-CANCEL、S-RESET-BYPASS-DURING"
    ),
)


COVERAGE_GROUPS = {
    "bypass": BYPASS_COVERAGE,
    "buffer_alloc": BUFFER_ALLOC_COVERAGE,
    "buffer_issue": BUFFER_ISSUE_COVERAGE,
    "buffer_full": BUFFER_FULL_COVERAGE,
    "concurrency": CONCURRENCY_COVERAGE,
    "dep_match": DEP_MATCH_COVERAGE,
    "dep_ack": DEP_ACK_COVERAGE,
    "out_handshake": OUT_HANDSHAKE_COVERAGE,
    "reset": RESET_COVERAGE,
}


INSTANCE_NAMES = {
    "bypass": "snoop_unit.bypass",
    "buffer_alloc": "snoop_unit.buffer_alloc",
    "buffer_issue": "snoop_unit.buffer_issue",
    "buffer_full": "snoop_unit.buffer_full",
    "concurrency": "snoop_unit.concurrency",
    "dep_match": "snoop_unit.dep_match",
    "dep_ack": "snoop_unit.dep_ack",
    "out_handshake": "snoop_unit.out_handshake",
    "reset": "snoop_unit.reset",
}


SAMPLE_FIELDS = {
    "bypass": ("io_in_valid", "bypass_route", "bypass_replsnp", "bypass_dep_match"),
    "buffer_alloc": ("io_in_valid", "alloc_action", "alloc_occupancy_before"),
    "buffer_issue": (
        "io_out_valid",
        "io_out_ready",
        "issue_valid_ready",
        "issue_source",
        "issue_ready_count",
        "issue_stall_phase",
        "issue_ready_transition",
    ),
    "buffer_full": (
        "buffer_full_state",
        "full_bypass_accept",
        "full_overflow_diag",
    ),
    "concurrency": (
        "concurrent_event",
        "buffer_slot_state",
        "concurrent_new_item",
    ),
    "dep_match": (
        "io_in_valid",
        "dep_match_outcome",
        "dep_match_multi",
    ),
    "dep_ack": ("ack_class", "ack_waiter_count"),
    "out_handshake": (
        "io_out_valid",
        "out_valid_ready",
        "out_source",
        "out_const_fields",
        "out_const_violation",
    ),
    "reset": (
        "reset_phase",
        "post_reset_outcome",
        "reset_diag",
    ),
}


COVERAGE_SPECS = {
    "bypass": {
        "behavior_group": "FG-BYPASS",
        "requirement": "FC-BYPASS",
        "checkpoints": ("CK-BYPASS",),
        "scenarios": (
            "S-BYPASS-EMPTY-READY",
            "S-BYPASS-NOMATCH-REPLSNP1",
            "S-BYPASS-BACKPRESSURE-BUFFER",
            "S-BYPASS-BLOCKED-BY-READY",
        ),
        "observed_attributes": "io_in_valid, io_in_bits_replSnp, io_out_ready, io_out_valid, io_out_bits_*, model canFlow/ready_count/dep_match",
    },
    "buffer_alloc": {
        "behavior_group": "FG-BUFFER",
        "requirement": "FC-BUFFER-ALLOC",
        "checkpoints": ("CK-BUFFER-ALLOC",),
        "scenarios": ("S-ALLOC-FIELD-HOLD", "S-ALLOC-LOWEST-SLOT", "S-ALLOC-DEP-WAITING"),
        "observed_attributes": "io_in_valid, io_out_ready, model pre-write occupancy/valid mask, prev-cycle release, dep_match",
    },
    "buffer_issue": {
        "behavior_group": "FG-BUFFER",
        "requirement": "FC-BUFFER-ISSUE",
        "checkpoints": ("CK-BUFFER-ISSUE", "CK-OUT-HANDSHAKE"),
        "scenarios": ("S-ISSUE-RR-DRAIN", "S-ISSUE-BACKPRESSURE"),
        "observed_attributes": "io_out_valid, io_out_ready, io_out_bits_*, model ready_count/source/prev-cycle state",
    },
    "buffer_full": {
        "behavior_group": "FG-BUFFER",
        "requirement": "FC-BUFFER-FULL",
        "checkpoints": ("CK-BUFFER-FULL",),
        "scenarios": (
            "S-FULL-DROP-17TH",
            "S-FULL-SAMECYCLE-RELEASE",
            "S-FULL-BYPASS-WHEN-FULL",
        ),
        "observed_attributes": "io_in_valid, io_out_ready, model occupancy/ready_count, bypass/accept classification",
    },
    "concurrency": {
        "behavior_group": "FG-BUFFER",
        "requirement": "FC-CONCURRENCY",
        "checkpoints": ("CK-CONCURRENCY",),
        "scenarios": ("S-CONC-ISSUE-ALLOC",),
        "observed_attributes": "io_in_valid, io_out_valid&io_out_ready, model alloc/pre-write occupancy",
    },
    "dep_match": {
        "behavior_group": "FG-DEP",
        "requirement": "FC-DEP-MATCH",
        "checkpoints": ("CK-DEP-MATCH",),
        "scenarios": ("S-DEP-MATCH-POS", "S-DEP-MATCH-NEG", "S-DEP-MATCH-MULTI"),
        "observed_attributes": "io_in_valid, io_in_bits_replSnp, io_in_bits_tag/set, io_respInfo_0..15 fields",
    },
    "dep_ack": {
        "behavior_group": "FG-DEP",
        "requirement": "FC-DEP-ACK",
        "checkpoints": ("CK-DEP-ACK",),
        "scenarios": (
            "S-DEP-ACK-MATCH",
            "S-DEP-ACK-NEG",
            "S-DEP-ACK-MULTI",
            "S-DEP-ACK-SAMECYCLE-WRITE",
        ),
        "observed_attributes": "io_ack_valid/opcode/txnID, io_in_valid, model waiting set (waitID/index)",
    },
    "out_handshake": {
        "behavior_group": "FG-OUT",
        "requirement": "FC-OUT-HANDSHAKE",
        "checkpoints": ("CK-OUT-HANDSHAKE",),
        "scenarios": ("S-OUT-HANDSHAKE", "S-OUT-CONST-FIELDS", "S-OUT-REPLSNP-OBS"),
        "observed_attributes": "io_out_valid, io_out_ready, io_out_bits_set/bank/tag/snpVec_0/txnID/fwdNID/fwdTxnID/chiOpcode/retToSrc/doNotGoToSD",
    },
    "reset": {
        "behavior_group": "FG-RESET",
        "requirement": "FC-RESET",
        "checkpoints": ("CK-RESET",),
        "scenarios": ("S-RESET-CANCEL", "S-RESET-BYPASS-DURING", "S-RESET-POST-EMPTY"),
        "observed_attributes": "reset, io_in_valid, io_out_ready, io_out_valid, model occupancy",
    },
}


SAMPLE_ENTRY = (
    "env monitor/consumer path calls group.sample(snapshot) on the shared instances from "
    "instantiate_coverage() at each rising clock edge and on asynchronous reset assertion; "
    "comparison and coverage read the same immutable snapshot."
)


def _instantiate_one(definition, name, run_id, run_metadata, capture):
    group_run_id = None if run_id is None else f"{run_id}/{name}"
    return definition.instantiate(
        INSTANCE_NAMES[name],
        run_id=group_run_id,
        run_metadata=run_metadata,
        capture=capture,
    )


def instantiate_coverage(run_id=None, run_metadata=None, capture=True):
    """Instantiate one formal cover group per requirement family for a run."""
    return {
        "bypass": _instantiate_one(BYPASS_COVERAGE, "bypass", run_id, run_metadata, capture),
        "buffer_alloc": _instantiate_one(BUFFER_ALLOC_COVERAGE, "buffer_alloc", run_id, run_metadata, capture),
        "buffer_issue": _instantiate_one(BUFFER_ISSUE_COVERAGE, "buffer_issue", run_id, run_metadata, capture),
        "buffer_full": _instantiate_one(BUFFER_FULL_COVERAGE, "buffer_full", run_id, run_metadata, capture),
        "concurrency": _instantiate_one(CONCURRENCY_COVERAGE, "concurrency", run_id, run_metadata, capture),
        "dep_match": _instantiate_one(DEP_MATCH_COVERAGE, "dep_match", run_id, run_metadata, capture),
        "dep_ack": _instantiate_one(DEP_ACK_COVERAGE, "dep_ack", run_id, run_metadata, capture),
        "out_handshake": _instantiate_one(OUT_HANDSHAKE_COVERAGE, "out_handshake", run_id, run_metadata, capture),
        "reset": _instantiate_one(RESET_COVERAGE, "reset", run_id, run_metadata, capture),
    }


def build_coverage_groups(run_id=None, run_metadata=None):
    """Environment-facing alias that creates the formal groups for one run."""
    return instantiate_coverage(run_id=run_id, run_metadata=run_metadata, capture=True)


class CoverageModel:
    """Formal cover groups for one run plus their single manual sampling entry.

    The environment/monitor creates one ``CoverageModel`` per run and calls
    ``sample_cycle(snapshot)`` at each rising clock edge (and on asynchronous
    reset assertion) with the same immutable snapshot used for comparison.
    Each formal group instance is sampled directly through its own ``sample()``
    call; tests do not sample these instances independently.
    """

    def __init__(self, run_id=None, run_metadata=None, capture=True):
        self.bypass = _instantiate_one(BYPASS_COVERAGE, "bypass", run_id, run_metadata, capture)
        self.buffer_alloc = _instantiate_one(BUFFER_ALLOC_COVERAGE, "buffer_alloc", run_id, run_metadata, capture)
        self.buffer_issue = _instantiate_one(BUFFER_ISSUE_COVERAGE, "buffer_issue", run_id, run_metadata, capture)
        self.buffer_full = _instantiate_one(BUFFER_FULL_COVERAGE, "buffer_full", run_id, run_metadata, capture)
        self.concurrency = _instantiate_one(CONCURRENCY_COVERAGE, "concurrency", run_id, run_metadata, capture)
        self.dep_match = _instantiate_one(DEP_MATCH_COVERAGE, "dep_match", run_id, run_metadata, capture)
        self.dep_ack = _instantiate_one(DEP_ACK_COVERAGE, "dep_ack", run_id, run_metadata, capture)
        self.out_handshake = _instantiate_one(OUT_HANDSHAKE_COVERAGE, "out_handshake", run_id, run_metadata, capture)
        self.reset = _instantiate_one(RESET_COVERAGE, "reset", run_id, run_metadata, capture)
        self.groups = {
            "bypass": self.bypass,
            "buffer_alloc": self.buffer_alloc,
            "buffer_issue": self.buffer_issue,
            "buffer_full": self.buffer_full,
            "concurrency": self.concurrency,
            "dep_match": self.dep_match,
            "dep_ack": self.dep_ack,
            "out_handshake": self.out_handshake,
            "reset": self.reset,
        }

    def sample_cycle(self, snapshot):
        """Sample every formal group from one shared per-cycle snapshot dict."""
        self.bypass.sample({field: snapshot[field] for field in SAMPLE_FIELDS["bypass"]})
        self.buffer_alloc.sample({field: snapshot[field] for field in SAMPLE_FIELDS["buffer_alloc"]})
        self.buffer_issue.sample({field: snapshot[field] for field in SAMPLE_FIELDS["buffer_issue"]})
        self.buffer_full.sample({field: snapshot[field] for field in SAMPLE_FIELDS["buffer_full"]})
        self.concurrency.sample({field: snapshot[field] for field in SAMPLE_FIELDS["concurrency"]})
        self.dep_match.sample({field: snapshot[field] for field in SAMPLE_FIELDS["dep_match"]})
        self.dep_ack.sample({field: snapshot[field] for field in SAMPLE_FIELDS["dep_ack"]})
        self.out_handshake.sample({field: snapshot[field] for field in SAMPLE_FIELDS["out_handshake"]})
        self.reset.sample({field: snapshot[field] for field in SAMPLE_FIELDS["reset"]})


def sample_snapshot(groups, snapshot):
    """Deprecated dict helper; prefer CoverageModel.sample_cycle for new wiring."""
    model = groups if isinstance(groups, CoverageModel) else None
    if model is not None:
        model.sample_cycle(snapshot)
        return
    for name, fields in SAMPLE_FIELDS.items():
        groups[name].sample({field: snapshot[field] for field in fields})
