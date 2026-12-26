"""TLBFA functional coverage model.

Traceability to ut_project/docs/spec/design/TLBFA.md and
ut_project/docs/spec/verification/TLBFA.md:

- FG-API / FC-INPUT / CK-SAMPLE        -> INPUT_SAMPLE
- FG-CORE / FC-DATA / CK-LOOKUP        -> LOOKUP_RESULT, FILL_TRANSFORM
- FG-CORE / FC-DATA / CK-TOUCH         -> TOUCH_NOTIFY
- FG-RECOVERY / FC-INVALIDATE / CK-CLEAR -> INVALIDATE_CLEAR

Sampling convention:
The environment monitor/checker captures one real DUT snapshot per transaction
or event and calls the matching sample_* entry below.  The same snapshot is
used for the independent comparison.  Every sample snapshot must contain all
point fields of that group; fields that are not applicable use the documented
sentinel (int -1 for numeric points, "not_applicable" for categorical points)
which maps to an explicit ignore bin.  Formal groups keep capture=True and the
project default goal (100%).  run_schema_selftest() uses capture=False copies
and only validates the coverage model schema; it is never DUT evidence.

Field classification rules used by the monitor:
- lookup_result.result: "hit" when DUT hit=1; "multihit" when io_multiHit=1;
  "rejected" when the independent model finds a matching candidate excluded by
  F or M while DUT hit=0; otherwise "miss".
- lookup_result.asid_match: "matched", "mismatched", "skipped_global",
  "skipped_mode2" for a candidate entry; "no_candidate" when no entry matches
  tag/VPN/level at all.
- lookup_result.vmid_match: "matched", "mismatched_stored", "mismatched_highbits",
  "skipped_mode0" for a candidate entry; "no_candidate" when none.
- lookup_result.level / n_bit / subentry / ppn_concat: only for a unique hit,
  else the numeric NA sentinel (-1) or "not_applicable".
- fill_transform.way_index: legal fills way 0..47; OOB fills (48..63) are sampled
  in TOUCH_NOTIFY only and map to the ignored oob_negative bin here.
- invalidate_clear.clear_effect: one classification per cleared/preserved probe
  outcome; multiple samples per scenario are expected.
"""

from toffee import Bin, CoverGroupDef, CoverPointDef, CrossDef

NA = -1

# ---------------------------------------------------------------------------
# FG-API / FC-INPUT / CK-SAMPLE
# ---------------------------------------------------------------------------

_INPUT_SAMPLE_DEF = CoverGroupDef(
    "ck_sample_input",
    (
        CoverPointDef(
            "read_req",
            {"no_read": Bin.values(0), "read": Bin.values(1)},
            description="[CK-SAMPLE] 沿前采样 io_r_req_0_valid 的读请求有效位",
        ),
        CoverPointDef(
            "write_req",
            {"no_write": Bin.values(0), "write": Bin.values(1)},
            description="[CK-SAMPLE] 沿前采样 io_w_valid 的回填有效位",
        ),
        CoverPointDef(
            "fence_req",
            {"no_fence": Bin.values(0), "fence": Bin.values(1)},
            description="[CK-SAMPLE] 沿前采样 io_sfence_valid 的栅栏有效位",
        ),
        CoverPointDef(
            "cycle_operation",
            {
                "idle": Bin.values(0),
                "lookup_only": Bin.values(1),
                "fill_only": Bin.values(2),
                "lookup_fill": Bin.values(3),
                "fence_only": Bin.values(4),
                "lookup_fence": Bin.values(5),
                "fill_fence": Bin.values(6),
                "lookup_fill_fence": Bin.values(7),
            },
            description="[CK-SAMPLE] 同一采样沿 lookup/fill/fence 三类有效位的组合",
        ),
        CoverPointDef(
            "read_sequence",
            {
                "read_after_gap": Bin.values("read_after_gap"),
                "back_to_back_read": Bin.values("back_to_back_read"),
                "no_read": Bin.values("no_read"),
            },
            description="[CK-SAMPLE] 连续读与空拍序列（前拍是否存在有效读）",
        ),
        CoverPointDef(
            "context_transition",
            {
                "stable": Bin.values("stable"),
                "satp_asid_changed": Bin.values("satp_asid_changed"),
                "vsatp_asid_changed": Bin.values("vsatp_asid_changed"),
                "hgatp_vmid_changed": Bin.values("hgatp_vmid_changed"),
                "multiple_changed": Bin.values("multiple_changed"),
            },
            description="[CK-SAMPLE, CK-LOOKUP] 相邻采样沿之间实时 context 的变化类别",
        ),
        CoverPointDef(
            "pfclear_level",
            {"low": Bin.values(0), "high": Bin.values(1)},
            description="[CK-SAMPLE, CK-CLEAR] 沿前 io_pfClear 独立电平采样",
        ),
    ),
    description="FG-API / FC-INPUT / CK-SAMPLE：采样与一拍读历史覆盖。",
)

# ---------------------------------------------------------------------------
# FG-CORE / FC-DATA / CK-LOOKUP (query result and attribute domains)
# ---------------------------------------------------------------------------

_LOOKUP_RESULT_DEF = CoverGroupDef(
    "ck_lookup_result",
    (
        CoverPointDef(
            "mode",
            {
                "mode0": Bin.values(0),
                "mode1": Bin.values(1),
                "mode2": Bin.values(2),
                "mode3": Bin.values(3),
            },
            description="[CK-LOOKUP] 查询请求 io_r_req_0_bits_s2xlate 的四模式取值",
        ),
        CoverPointDef(
            "result",
            {
                "miss": Bin.values("miss"),
                "hit": Bin.values("hit"),
                "multihit": Bin.values("multihit"),
                "rejected": Bin.values("rejected"),
            },
            description="[CK-LOOKUP] 读后一拍响应结果域（未命中/唯一命中/冲突/被拒绝）",
        ),
        CoverPointDef(
            "level",
            {
                "level0": Bin.values(0),
                "level1": Bin.values(1),
                "level2": Bin.values(2),
                "level3": Bin.values(3),
                "not_applicable": Bin.ignore(Bin.values(NA)),
            },
            description="[CK-LOOKUP] 命中表项的级别（0..3）及非命中时的忽略占位",
        ),
        CoverPointDef(
            "n_bit",
            {
                "n0": Bin.values(0),
                "n1": Bin.values(1),
                "not_applicable": Bin.ignore(Bin.values(NA)),
            },
            description="[CK-LOOKUP] 命中表项的 N 位及非命中时的忽略占位",
        ),
        CoverPointDef(
            "subentry",
            {
                "sub0": Bin.values(0),
                "sub1": Bin.values(1),
                "sub2": Bin.values(2),
                "sub3": Bin.values(3),
                "sub4": Bin.values(4),
                "sub5": Bin.values(5),
                "sub6": Bin.values(6),
                "sub7": Bin.values(7),
                "not_applicable": Bin.ignore(Bin.values(NA)),
            },
            description="[CK-LOOKUP] 命中选中的低三位子项索引及非命中时的忽略占位",
        ),
        CoverPointDef(
            "asid_match",
            {
                "matched": Bin.values("matched"),
                "mismatched": Bin.values("mismatched"),
                "skipped_global": Bin.values("skipped_global"),
                "skipped_mode2": Bin.values("skipped_mode2"),
                "no_candidate": Bin.values("no_candidate"),
            },
            description="[CK-LOOKUP] ASID/全局位/模式 2 跳过与不匹配的匹配归类",
        ),
        CoverPointDef(
            "vmid_match",
            {
                "matched": Bin.values("matched"),
                "mismatched_stored": Bin.values("mismatched_stored"),
                "mismatched_highbits": Bin.values("mismatched_highbits"),
                "skipped_mode0": Bin.values("skipped_mode0"),
                "no_candidate": Bin.values("no_candidate"),
            },
            description="[CK-LOOKUP] 非零模式 VMID 零扩展匹配、高位非零不匹配与模式 0 跳过归类",
        ),
        CoverPointDef(
            "ppn_concat",
            {
                "level0_plain": Bin.values("level0_plain"),
                "level0_n": Bin.values("level0_n"),
                "level1": Bin.values("level1"),
                "level2": Bin.values("level2"),
                "level3": Bin.values("level3"),
                "not_applicable": Bin.ignore(Bin.values("not_applicable")),
            },
            description="[CK-LOOKUP] 命中时按级别/N 的 36 位 PPN 拼接类别",
        ),
    ),
    (
        CrossDef(
            "mode_x_result",
            ("mode", "result"),
            description="[CK-LOOKUP] 四模式与响应结果域的交叉",
        ),
    ),
    description="FG-CORE / FC-DATA / CK-LOOKUP：查询匹配、结果域与页号拼接覆盖。",
)

# ---------------------------------------------------------------------------
# FG-CORE / FC-DATA / CK-LOOKUP (fill transform domains)
# ---------------------------------------------------------------------------

_FILL_TRANSFORM_DEF = CoverGroupDef(
    "ck_lookup_fill",
    (
        CoverPointDef(
            "fill_mode",
            {
                "mode0": Bin.values(0),
                "mode1": Bin.values(1),
                "mode2": Bin.values(2),
                "mode3": Bin.values(3),
            },
            description="[CK-LOOKUP] 合法回填 io_w_bits_data_s2xlate 的四模式取值",
        ),
        CoverPointDef(
            "way_index",
            {
                "way0": Bin.values(0),
                "way_mid": Bin.ranges((1, 46)),
                "way47": Bin.values(47),
                "oob_negative": Bin.ignore(Bin.ranges((48, 63))),
            },
            description="[CK-LOOKUP] 合法回填路号 0/1..46/47 边界；越界负测在触摸组统计",
        ),
        CoverPointDef(
            "mode2_s2_level",
            {
                "level0": Bin.values(0),
                "level1": Bin.values(1),
                "level2": Bin.values(2),
                "level3": Bin.values(3),
                "not_applicable": Bin.ignore(Bin.values(NA)),
            },
            description="[CK-LOOKUP] 模式 2 由 s2_entry_level 决定 PPN 低位替换的级别",
        ),
        CoverPointDef(
            "mode2_s2_n",
            {
                "n0": Bin.values(0),
                "n1": Bin.values(1),
                "not_applicable": Bin.ignore(Bin.values(NA)),
            },
            description="[CK-LOOKUP] 模式 2 由 s2_entry_n 决定零级 N 的 PPN 低位替换",
        ),
        CoverPointDef(
            "mode2_subentry",
            {
                "sub0": Bin.values(0),
                "sub1": Bin.values(1),
                "sub2": Bin.values(2),
                "sub3": Bin.values(3),
                "sub4": Bin.values(4),
                "sub5": Bin.values(5),
                "sub6": Bin.values(6),
                "sub7": Bin.values(7),
                "not_applicable": Bin.ignore(Bin.values(NA)),
            },
            description="[CK-LOOKUP] 模式 2 由 s2_entry_tag 低三位独热生成 valididx/pteidx 的子项索引",
        ),
        CoverPointDef(
            "mode3_inner_level_case",
            {
                "min_level": Bin.values("min_level"),
                "s1_pf_override": Bin.values("s1_pf_override"),
                "s1_af_override": Bin.values("s1_af_override"),
                "s2_fault_override": Bin.values("s2_fault_override"),
                "not_applicable": Bin.ignore(Bin.values("not_applicable")),
            },
            description="[CK-LOOKUP] 模式 3 inner_level 正常取两级较小值及 PF/AF/s2 故障覆盖分支",
        ),
        CoverPointDef(
            "mode3_n_combine",
            {
                "n_combined_0": Bin.values("n_combined_0"),
                "n_combined_1": Bin.values("n_combined_1"),
                "not_applicable": Bin.ignore(Bin.values("not_applicable")),
            },
            description="[CK-LOOKUP] 模式 3 两阶段 N 与级别非零组合得到的存储 N 结果",
        ),
    ),
    description="FG-CORE / FC-DATA / CK-LOOKUP：回填模式变换与边界路号覆盖。",
)

# ---------------------------------------------------------------------------
# FG-CORE / FC-DATA / CK-TOUCH
# ---------------------------------------------------------------------------

_TOUCH_NOTIFY_DEF = CoverGroupDef(
    "ck_touch_notify",
    (
        CoverPointDef(
            "write_valid",
            {"write_invalid": Bin.values(0), "write_valid": Bin.values(1)},
            description="[CK-TOUCH] 触发触摸周期沿前 io_w_valid 的有效位",
        ),
        CoverPointDef(
            "touch_source",
            {
                "no_touch": Bin.values("no_touch"),
                "write_touch": Bin.values("write_touch"),
                "read_touch": Bin.values("read_touch"),
            },
            description="[CK-TOUCH] 次拍 io_access_0_touch_ways_valid 的实际来源",
        ),
        CoverPointDef(
            "touch_scenario",
            {
                "idle": Bin.values("idle"),
                "write_only": Bin.values("write_only"),
                "read_hit_only": Bin.values("read_hit_only"),
                "read_miss_no_touch": Bin.values("read_miss_no_touch"),
                "concurrent_same_way": Bin.values("concurrent_same_way"),
                "concurrent_diff_way": Bin.values("concurrent_diff_way"),
            },
            description="[CK-TOUCH] 单独写/读命中/读未命中/同路与异路并发读写场景",
        ),
        CoverPointDef(
            "touch_way_range",
            {
                "way0": Bin.values(0),
                "way_mid": Bin.ranges((1, 46)),
                "way47": Bin.values(47),
                "oob_48_63": Bin.ranges((48, 63)),
                "no_touch": Bin.ignore(Bin.values(NA)),
            },
            description="[CK-TOUCH] 触摸路号 6 位边界 0/1..46/47 与越界 48..63 原值保留",
        ),
    ),
    description="FG-CORE / FC-DATA / CK-TOUCH：写优先触摸、读通知与越界路号覆盖。",
)

# ---------------------------------------------------------------------------
# FG-RECOVERY / FC-INVALIDATE / CK-CLEAR
# ---------------------------------------------------------------------------

_INVALIDATE_CLEAR_DEF = CoverGroupDef(
    "ck_clear_invalidate",
    (
        CoverPointDef(
            "fault_d",
            {
                "no_fault": Bin.values("no_fault"),
                "non_zero_s1_pf": Bin.values("non_zero_s1_pf"),
                "mode23_s2_gpf": Bin.values("mode23_s2_gpf"),
                "af_only": Bin.values("af_only"),
            },
            description="[CK-CLEAR] 逐路故障 D 来源定义与 AF 单独不触发 D",
        ),
        CoverPointDef(
            "reject_source",
            {
                "none": Bin.values("none"),
                "hw_prefetch": Bin.values("hw_prefetch"),
                "refresh_pfclear": Bin.values("refresh_pfclear"),
            },
            description="[CK-CLEAR] 拒绝集合 F 的预取来源与刷新清故障来源",
        ),
        CoverPointDef(
            "refresh_config",
            {
                "disabled": Bin.values("disabled"),
                "enabled_pfclear_low": Bin.values("enabled_pfclear_low"),
                "enabled_pfclear_high": Bin.values("enabled_pfclear_high"),
            },
            description="[CK-CLEAR] pfRefresh_enable 与 pfClear 电平组合",
        ),
        CoverPointDef(
            "sfence_priority",
            {
                "none": Bin.values("none"),
                "hg": Bin.values("hg"),
                "hv": Bin.values("hv"),
                "normal": Bin.values("normal"),
            },
            description="[CK-CLEAR] 栅栏优先级 HG > HV > 普通解析结果",
        ),
        CoverPointDef(
            "normal_ignore_branch",
            {
                "not_applicable": Bin.values("not_applicable"),
                "rs1": Bin.values("rs1"),
                "fencevirt": Bin.values("fencevirt"),
                "bme_ncmode": Bin.values("bme_ncmode"),
                "address": Bin.values("address"),
            },
            description="[CK-CLEAR] 普通栅栏忽略地址三种条件与地址型分支归类",
        ),
        CoverPointDef(
            "sfence_rs2",
            {
                "rs2_0": Bin.values(0),
                "rs2_1": Bin.values(1),
                "not_applicable": Bin.ignore(Bin.values(NA)),
            },
            description="[CK-CLEAR] 栅栏 rs2 限制 ASID/全局位与否",
        ),
        CoverPointDef(
            "clear_effect",
            {
                "hg_cleared": Bin.values("hg_cleared"),
                "hv_cleared": Bin.values("hv_cleared"),
                "normal_cleared": Bin.values("normal_cleared"),
                "refresh_cleared": Bin.values("refresh_cleared"),
                "fault_rejected": Bin.values("fault_rejected"),
                "multihit_cleared": Bin.values("multihit_cleared"),
                "reset_cleared": Bin.values("reset_cleared"),
                "write_protected_preserve": Bin.values("write_protected_preserve"),
                "control_preserved": Bin.values("control_preserved"),
            },
            description="[CK-CLEAR] 清除/拒绝/同路写保护/保留对照的逐路探针结果",
        ),
        CoverPointDef(
            "reset_recovery",
            {
                "not_applicable": Bin.values("not_applicable"),
                "post_reset_probe_miss": Bin.values("post_reset_probe_miss"),
                "refill_then_hit": Bin.values("refill_then_hit"),
            },
            description="[CK-CLEAR] 异步复位后旧项探针不命中与重新回填恢复命中",
        ),
        CoverPointDef(
            "concurrency_kind",
            {
                "none": Bin.values("none"),
                "fence_plus_write": Bin.values("fence_plus_write"),
                "fault_refresh_plus_read": Bin.values("fault_refresh_plus_read"),
                "multihit_plus_write": Bin.values("multihit_plus_write"),
                "refresh_plus_sameway_write": Bin.values("refresh_plus_sameway_write"),
            },
            description="[CK-CLEAR] 栅栏/故障刷新/多命中与同路写和同沿读并发组合",
        ),
    ),
    description="FG-RECOVERY / FC-INVALIDATE / CK-CLEAR：故障/刷新/栅栏/多命中/复位清除覆盖。",
)

# ---------------------------------------------------------------------------
# Formal instances (capture=True) and sampling entry points
# ---------------------------------------------------------------------------

INPUT_SAMPLE = _INPUT_SAMPLE_DEF.instantiate("tlbfa.input_sample")
LOOKUP_RESULT = _LOOKUP_RESULT_DEF.instantiate("tlbfa.lookup_result")
FILL_TRANSFORM = _FILL_TRANSFORM_DEF.instantiate("tlbfa.fill_transform")
TOUCH_NOTIFY = _TOUCH_NOTIFY_DEF.instantiate("tlbfa.touch_notify")
INVALIDATE_CLEAR = _INVALIDATE_CLEAR_DEF.instantiate("tlbfa.invalidate_clear")

FORMAL_DEFINITIONS = {
    "input_sample": _INPUT_SAMPLE_DEF,
    "lookup_result": _LOOKUP_RESULT_DEF,
    "fill_transform": _FILL_TRANSFORM_DEF,
    "touch_notify": _TOUCH_NOTIFY_DEF,
    "invalidate_clear": _INVALIDATE_CLEAR_DEF,
}

FORMAL_GROUPS = {
    "input_sample": INPUT_SAMPLE,
    "lookup_result": LOOKUP_RESULT,
    "fill_transform": FILL_TRANSFORM,
    "touch_notify": TOUCH_NOTIFY,
    "invalidate_clear": INVALIDATE_CLEAR,
}

CHECKPOINT_GROUPS = {
    "CK-SAMPLE": ("input_sample",),
    "CK-LOOKUP": ("lookup_result", "fill_transform"),
    "CK-TOUCH": ("touch_notify",),
    "CK-CLEAR": ("invalidate_clear",),
}

# When each formal group is valid to sample and where the same snapshot is
# compared against the independent model.  Idle/reset cycles are excluded from
# transaction groups so they cannot be miscounted as real accepted transactions.
CHECKPOINT_SAMPLING_CONTRACT = {
    "CK-SAMPLE": {
        "requirement": "FC-INPUT",
        "behavior_group": "FG-API",
        "groups": ("input_sample",),
        "sampling_condition": (
            "One snapshot per post-reset active rising edge after the environment "
            "has established history, with request/context/write/fence fields "
            "stable before the edge; reset cycles and pre-history cycles excluded."
        ),
        "comparison_location": (
            "Per-edge response/conflict/touch snapshot compared with the "
            "independent sampling-history model at the response edge "
            "(M-INPUT-SAMPLE-READ/IDLE/CONTEXT/FILLSFENCE)."
        ),
        "entry": "sample_input_cycle",
    },
    "CK-LOOKUP": {
        "requirement": "FC-DATA",
        "behavior_group": "FG-CORE",
        "groups": ("lookup_result", "fill_transform"),
        "sampling_condition": (
            "lookup_result: one snapshot per accepted lookup consumed on the next "
            "edge (idle/read-invalid excluded); fill_transform: one snapshot per "
            "accepted legal fill way 0..47."
        ),
        "comparison_location": (
            "Monitor/scoreboard compares hit/multiHit/ppn_0/pbmt/g_pbmt/perm/"
            "g_perm/s2xlate at the response edge with the independent per-way "
            "table, and samples the same snapshot (M-MODE*/M-MATCH*/M-PPN*)."
        ),
        "entry": "sample_lookup_result / sample_fill_transform",
    },
    "CK-TOUCH": {
        "requirement": "FC-DATA",
        "behavior_group": "FG-CORE",
        "groups": ("touch_notify",),
        "sampling_condition": (
            "One snapshot per announced touch window following a valid write or a "
            "previous valid read with hit; next-edge io_access_0_touch_ways_* is "
            "captured; idle cycles without touch excluded."
        ),
        "comparison_location": (
            "Next-edge touch valid/bits compared with the independent write/read-"
            "hit history model together with result/conflict (M-TOUCH-WRITE-PRIO/"
            "SAMEWAY/READ/WRITE-INVALID/OOB-*)."
        ),
        "entry": "sample_touch_cycle",
    },
    "CK-CLEAR": {
        "requirement": "FC-INVALIDATE",
        "behavior_group": "FG-RECOVERY",
        "groups": ("invalidate_clear",),
        "sampling_condition": (
            "One snapshot per clear/fence/fault/multihit/reset event after probe "
            "lookups observe cleared and preserved ways (and next-edge touch); "
            "sampled only once the probe responses are consumed."
        ),
        "comparison_location": (
            "Probe hit/conflict/reject results compared with the independent "
            "P-CLEAR priority/set model at each probe response edge "
            "(M-CLEAR-*); cross-reset history remains deferred per OPEN-ENV-01."
        ),
        "entry": "sample_clear_event",
    },
}

INPUT_SAMPLE_FIELDS = (
    "read_req", "write_req", "fence_req", "cycle_operation",
    "read_sequence", "context_transition", "pfclear_level",
)
LOOKUP_RESULT_FIELDS = (
    "mode", "result", "level", "n_bit", "subentry",
    "asid_match", "vmid_match", "ppn_concat",
)
FILL_TRANSFORM_FIELDS = (
    "fill_mode", "way_index", "mode2_s2_level", "mode2_s2_n",
    "mode2_subentry", "mode3_inner_level_case", "mode3_n_combine",
)
TOUCH_NOTIFY_FIELDS = (
    "write_valid", "touch_source", "touch_scenario", "touch_way_range",
)
INVALIDATE_CLEAR_FIELDS = (
    "fault_d", "reject_source", "refresh_config", "sfence_priority",
    "normal_ignore_branch", "sfence_rs2", "clear_effect",
    "reset_recovery", "concurrency_kind",
)

SAMPLE_FIELDS = {
    "input_sample": INPUT_SAMPLE_FIELDS,
    "lookup_result": LOOKUP_RESULT_FIELDS,
    "fill_transform": FILL_TRANSFORM_FIELDS,
    "touch_notify": TOUCH_NOTIFY_FIELDS,
    "invalidate_clear": INVALIDATE_CLEAR_FIELDS,
}


def encode_cycle_operation(read_valid, write_valid, fence_valid):
    """Encode the three 1-bit op valid inputs as the cycle_operation bin value."""
    return (
        int(bool(read_valid))
        | (int(bool(write_valid)) << 1)
        | (int(bool(fence_valid)) << 2)
    )


def classify_read_sequence(read_valid, previous_read_valid):
    """Classify the valid-read history seen on adjacent sampling edges."""
    if not read_valid:
        return "no_read"
    return "back_to_back_read" if previous_read_valid else "read_after_gap"


def classify_context_transition(previous, current):
    """Classify which realtime CSR context fields changed between edges."""
    changed = [
        field
        for field in ("satp_asid", "vsatp_asid", "hgatp_vmid")
        if previous.get(field) != current.get(field)
    ]
    if not changed:
        return "stable"
    if len(changed) > 1:
        return "multiple_changed"
    return {
        "satp_asid": "satp_asid_changed",
        "vsatp_asid": "vsatp_asid_changed",
        "hgatp_vmid": "hgatp_vmid_changed",
    }[changed[0]]


def _require_fields(snapshot, required):
    missing = [key for key in required if key not in snapshot]
    if missing:
        raise KeyError(f"missing coverage snapshot fields: {missing}")


def sample_input_cycle(snapshot):
    """CK-SAMPLE: sample one observed rising edge (active, post-reset window)."""
    _require_fields(snapshot, INPUT_SAMPLE_FIELDS)
    return INPUT_SAMPLE.sample(snapshot)


def sample_lookup_result(snapshot):
    """CK-LOOKUP: sample one consumed lookup response against its model class."""
    _require_fields(snapshot, LOOKUP_RESULT_FIELDS)
    return LOOKUP_RESULT.sample(snapshot)


def sample_fill_transform(snapshot):
    """CK-LOOKUP: sample one accepted legal fill transform classification."""
    _require_fields(snapshot, FILL_TRANSFORM_FIELDS)
    return FILL_TRANSFORM.sample(snapshot)


def sample_touch_cycle(snapshot):
    """CK-TOUCH: sample one touch notification window and its source."""
    _require_fields(snapshot, TOUCH_NOTIFY_FIELDS)
    return TOUCH_NOTIFY.sample(snapshot)


def sample_clear_event(snapshot):
    """CK-CLEAR: sample one clear/fence/fault/multihit/reset probe event."""
    _require_fields(snapshot, INVALIDATE_CLEAR_FIELDS)
    return INVALIDATE_CLEAR.sample(snapshot)


SAMPLE_ENTRIES = {
    "input_sample": sample_input_cycle,
    "lookup_result": sample_lookup_result,
    "fill_transform": sample_fill_transform,
    "touch_notify": sample_touch_cycle,
    "invalidate_clear": sample_clear_event,
}

SELFTEST_SNAPSHOTS = {
    "input_sample": {
        "read_req": 1,
        "write_req": 0,
        "fence_req": 0,
        "cycle_operation": encode_cycle_operation(1, 0, 0),
        "read_sequence": "read_after_gap",
        "context_transition": "stable",
        "pfclear_level": 0,
    },
    "lookup_result": {
        "mode": 0,
        "result": "hit",
        "level": 0,
        "n_bit": 0,
        "subentry": 0,
        "asid_match": "matched",
        "vmid_match": "skipped_mode0",
        "ppn_concat": "level0_plain",
    },
    "fill_transform": {
        "fill_mode": 2,
        "way_index": 0,
        "mode2_s2_level": 1,
        "mode2_s2_n": 0,
        "mode2_subentry": 3,
        "mode3_inner_level_case": "not_applicable",
        "mode3_n_combine": "not_applicable",
    },
    "touch_notify": {
        "write_valid": 1,
        "touch_source": "write_touch",
        "touch_scenario": "write_only",
        "touch_way_range": 0,
    },
    "invalidate_clear": {
        "fault_d": "no_fault",
        "reject_source": "none",
        "refresh_config": "disabled",
        "sfence_priority": "none",
        "normal_ignore_branch": "not_applicable",
        "sfence_rs2": NA,
        "clear_effect": "control_preserved",
        "reset_recovery": "not_applicable",
        "concurrency_kind": "none",
    },
}


def run_schema_selftest():
    """Model-level self-check using capture=False instances.

    Proves only that definitions accept representative snapshots and that every
    CK has a formal association.  It is not DUT functional evidence and must not
    be mixed into captured functional coverage counts.
    """
    import inspect
    import re
    import sys

    results = {}
    for name, definition in FORMAL_DEFINITIONS.items():
        probe = definition.instantiate(f"tlbfa.selftest.{name}", capture=False)
        sample = probe.sample(SELFTEST_SNAPSHOTS[name])
        if sample is None or probe.samples != 1:
            raise AssertionError(f"{name}: schema self-check sample was not recorded")
        results[name] = probe.report()

    source = inspect.getsource(sys.modules[__name__])
    associated = set()
    for match in re.finditer(r'description="\[([^\]]+)\]', source):
        for token in match.group(1).split(","):
            ck = token.strip().split("=")[0]
            if ck.startswith("CK-"):
                associated.add(ck)
    missing_ck = sorted(set(CHECKPOINT_GROUPS) - associated)
    if missing_ck:
        raise AssertionError(f"checkpoints missing formal association: {missing_ck}")
    return results
