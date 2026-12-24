"""Functional coverage model for the Rename DUT (Toffee CoverGroupDef/CoverPointDef).

Scope of this module
--------------------
This module declares the eight coverage targets registered in
'docs/spec/design/Rename.md' (section 覆盖目标):

    COV-NORMAL, COV-MOVE, COV-FUSION, COV-BOUNDARY,
    COV-PERF, COV-CONFIG, COV-RECOVERY, COV-STALL

Every cover point keeps the exact checkpoint ID (C-*) and requirement ID (R-*)
of the design contract in its description/source so the traceability chain

    requirement -> checkpoint -> coverage item -> sampling interface

is machine checkable (see POINT_SPECS, GROUP_SPECS and traceability_rows()).
The bin set follows 'docs/spec/verification/Rename.md' line 623: ingress accept,
the three srcType classes, move with/without an exception, fusion hit distance
and the three rs2 sources, compress group size and exception zeroing, redirect
load, commit release, LSQ filter and canAccept wait.

Evidence levels (never substitutes for each other)
--------------------------------------------------
* bin hit: a sampled value matched a documented bin.  It only proves that the
  monitor delivered a classified stimulus, not that the DUT is correct.
* scenario marker (@pytest.mark.scenario): declares a link between a test and a
  scenario ID from the verification spec.  It does not prove that the DUT was
  driven, sampled or compared.
* field checked: an independent model comparison actually ran and passed on
  the sampled transaction.

This module never marks a field checked, never fabricates a sample and never
claims DUT correctness.  A hit here is not a PASS.

Sampling interface
------------------
The transaction environment (env/) is not implemented yet.  This stage defines
the groups, the bins and the sampling contract only:

* instantiate_formal_groups() returns one CoverGroup per target.  The
  environment is expected to pass them to Execution(backend, coverage=[...])
  and to call group.sample(...) from its monitor.
* build_sample(group_name, **values) validates the exact key set.  A missing or
  unknown key raises CoverageModelError instead of being absorbed by a
  catch-all bin.  Formal groups deliberately contain no Bin.default() and no
  Bin.ignore() bin, so a value outside the documented bins is recorded by
  Toffee as unmatched (report()["points"][i]["unmatched"]) and must be treated
  by the monitor as a wiring/classification defect, never as coverage.
* unmatched_total(report) summarises those defects for the checker.

Because no environment exists yet, no formal group is instantiated or sampled
in this stage and no DUT behaviour is claimed.  The auxiliary group
SELFTEST_GROUP (capture=False) only proves that the Toffee sampling and report
surface used here works; it is not functional credit.

Gaps deliberately kept out of the formal bins
---------------------------------------------
GAPS lists the documented residual items.  In particular COV-PERF is modelled
with the four occupancy intervals only: the other 21 exported 6-bit io_perf_*
fields stay inferred/gap under OPEN-PERF-01 and are not counted as covered.
VL adjacent bypass and the fp/vec/vl table capacities are inferred only and
are labelled as such below.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Mapping, Optional, Sequence, Tuple

from toffee import Bin, CoverGroupDef, CoverPointDef, Execution, RisingEdge

__all__ = [
    "COV_TARGETS",
    "CHECKPOINTS",
    "REQUIREMENTS",
    "BEHAVIOR_GROUPS",
    "POINT_SPECS",
    "GROUP_SPECS",
    "SAMPLING_SPECS",
    "SamplingSpec",
    "sampling_rows",
    "FORMAL_GROUPS",
    "FORMAL_GROUPS_BY_NAME",
    "GAPS",
    "SELFTEST_GROUP",
    "CoverageModelError",
    "PointSpec",
    "GroupSpec",
    "formal_group_definitions",
    "instantiate_formal_groups",
    "instantiate_selftest_group",
    "bind_formal_groups",
    "coverage_execution",
    "CoverageSampler",
    "build_sample",
    "unmatched_total",
    "traceability_rows",
]

DESIGN_SPEC = "docs/spec/design/Rename.md"
VERIFICATION_SPEC = "docs/spec/verification/Rename.md"
INPUT_SPEC = "inputs/docs/Rename.md"


class CoverageModelError(ValueError):
    """Raised when a coverage sample does not match the declared schema."""


# ---------------------------------------------------------------------------
# Documented identifiers (copied verbatim from the design/verification specs)
# ---------------------------------------------------------------------------

COV_TARGETS: Dict[str, str] = {
    "COV-NORMAL": "正常重命名事务：8 槽满载、单槽、混合 srcType 的代表组合均经独立模型比较",
    "COV-MOVE": "移动消除：无异常 move 与含异常 move 两类均命中并比较",
    "COV-FUSION": "组内旁路与融合源选择：近端/远端命中、rs2 三种来源均有区分性样本",
    "COV-BOUNDARY": "压缩组与资源边界：1 槽组、8 槽组、异常归零均命中",
    "COV-PERF": "性能计数分箱：四个区间在有效采样下命中，计数与独立预期一致",
    "COV-CONFIG": "配置输入作用：singleStep=0/1 对同一序列产生可区分压缩结果",
    "COV-RECOVERY": "重定向与快照恢复：redirect x 快照项的有/无组合命中",
    "COV-STALL": "等待与空选择：资源满或下游 ready 低的等待条件被观察",
}

CHECKPOINTS: Dict[str, str] = {
    "C-INGRESS": "R-INGRESS",
    "C-RAT": "R-RAT",
    "C-ALLOC": "R-ALLOC",
    "C-MOVE": "R-MOVE",
    "C-FUSION": "R-FUSION",
    "C-COMPRESS": "R-COMPRESS",
    "C-EGRESS": "R-EGRESS",
    "C-ROBIDX": "R-ROBIDX",
    "C-REDIRECT": "R-REDIRECT",
    "C-COMMIT": "R-COMMIT",
    "C-SNAPSHOT": "R-SNAPSHOT",
    "C-LSQ": "R-LSQ",
    "C-CONFIG": "R-CONFIG",
    "C-PERF": "R-PERF",
    "C-CLOCK": "R-CLOCK",
    "C-OLD-VEC-PDEST": "R-OLD-VEC-PDEST",
    "C-VL-BYPASS": "R-VL-BYPASS",
    "C-CAP": "R-CAP",
    "C-PERF-EXPORT": "R-PERF-EXPORT",
    "C-DIFF-RAT-VL": "R-DIFF-RAT-VL",
}

REQUIREMENTS: Tuple[str, ...] = tuple(sorted(set(CHECKPOINTS.values())))

#: design behaviour groups -> the coverage targets that observe them
BEHAVIOR_GROUPS: Dict[str, Tuple[str, ...]] = {
    "G-INGRESS": ("COV-NORMAL", "COV-STALL"),
    "G-RAT": ("COV-NORMAL", "COV-FUSION"),
    "G-ALLOC": ("COV-NORMAL", "COV-BOUNDARY"),
    "G-MOVE": ("COV-MOVE",),
    "G-FUSION": ("COV-FUSION",),
    "G-COMPRESS": ("COV-BOUNDARY",),
    "G-EGRESS": ("COV-NORMAL",),
    "G-ROBIDX": ("COV-NORMAL", "COV-RECOVERY"),
    "G-REDIRECT": ("COV-RECOVERY",),
    "G-COMMIT": ("COV-NORMAL",),
    "G-SNAPSHOT": ("COV-RECOVERY",),
    "G-LSQ": ("COV-NORMAL", "COV-STALL"),
    "G-CONFIG": ("COV-CONFIG",),
    "G-PERF": ("COV-PERF",),
    "G-CLOCK": ("COV-NORMAL",),
    "G-VEC-OLD-PDEST": ("COV-NORMAL",),
    "G-DIFF-RAT": ("COV-NORMAL",),
}


# ---------------------------------------------------------------------------
# Sample encodings
#
# The monitor classifies a real snapshot into one of these integers; the bins
# below reference the same integers.  Keeping the encoding explicit avoids
# free-text values in the coverage database and keeps the mapping checkable.
# ---------------------------------------------------------------------------

class SrcTypeClass:
    INT_ONLY = 0
    FP_ONLY = 1
    VEC_ONLY = 2
    MIXED = 3


class NormalCrossClass:
    FULL_8_MIXED_SRC = 0
    FULL_8_SINGLE_SRC = 1
    SINGLE_LANE_ANY_SRC = 2
    PARTIAL_MULTI_CLASS = 3


class EgressCompare:
    ALL_FIELDS_MATCH = 0
    FIELD_MISMATCH = 1


class RobAdvance:
    NO_ACCEPT_NO_INCREMENT = 0
    TAIL_1 = 1
    TAIL_2_TO_7 = 2
    TAIL_8 = 3


class LsqLaneFilter:
    LANE0_PASS = 0
    OTHER_LANE_FILTER_PASS = 1
    OTHER_LANE_FILTER_DROP = 2


class CommitRelease:
    NONE = 0
    FP_RELEASE = 1
    VEC_RELEASE = 2
    VL_RELEASE = 3
    INT_NEED_FREE = 4


class VlBypassClass:
    NO_ADJACENT_HIT = 0
    ADJACENT_HIT = 1
    SLOT0_BASELINE = 2


class MoveResult:
    LEGAL_MOVE_ELIMINATED = 0
    MOVE_WITH_EXCEPTION_ALLOCATES = 1
    NON_MOVE_CONTROL = 2


class MoveExceptionClass:
    NO_EXCEPTION = 0
    EXC_CLASS_0 = 1
    EXC_CLASS_1 = 2
    EXC_CLASS_2 = 3
    EXC_CLASS_3 = 4
    EXC_CLASS_4 = 5
    EXC_CLASS_5 = 6
    EXC_CLASS_6 = 7
    MULTIPLE_EXCEPTIONS = 8
    NON_MOVE = 9


class IntAllocRequest:
    INT_ALLOC_EXCLUDED = 0
    INT_ALLOC_CONSUMED = 1


class BypassDistance:
    MISS_FALLBACK_RAT = 0
    NEAREST_1 = 1
    FAR_2_TO_7 = 2
    FALSE_DEPENDENCY_NO_BYPASS = 3


class Rs2Source:
    RS2_FROM_RS2 = 0
    RS2_FROM_RS1 = 1
    RS2_FROM_ZERO = 2
    DEFAULT = 3


class FusionSourceClass:
    INT_SOURCE = 0
    FP_SOURCE = 1
    VEC_SOURCE = 2


class FusionCrossClass:
    NEAR_HIT_RS2_OVERRIDE = 0
    NEAR_HIT_DEFAULT_RS2 = 1
    FAR_HIT_RS2_OVERRIDE = 2
    MISS_FALLBACK = 3


class CompressGroupSize:
    SIZE_1 = 1
    SIZE_2_TO_7 = 2
    SIZE_8 = 8


class ExceptionZeroing:
    CLEAN_GROUP = 0
    NON_FLUSH_PIPE_ZEROED = 1
    FLUSH_PIPE_ONLY_CONTROL = 2


class NumWbCorrection:
    NUMWB_1 = 0
    NUMWB_2_CORRECTED = 1
    NUMWB_OTHER = 2


class AllocTableThreshold:
    INT_8_FREE_ALLOCATE = 0
    INT_7_FREE_STALL = 1
    FP_TABLE_INFERRED = 2
    VEC_TABLE_INFERRED = 3
    VL_TABLE_INFERRED = 4


class PerfInterval:
    BELOW_0X37 = 0
    RANGE_0X37_TO_0X6E = 1
    RANGE_0X6F_TO_0XA6 = 2
    ABOVE_0XA6 = 3


class SingleStepPartition:
    COMPRESSION_ENABLED_SINGLESTEP_0 = 0
    COMPRESSION_DISABLED_SINGLESTEP_1 = 1


class ConfigPair:
    PAIR_DIFFERS = 0
    PAIR_IDENTICAL = 1


class RedirectLoad:
    VALUE_PLUS_ONE = 0
    FORMER_LEVEL_VALUE = 1
    REDIRECT_BEATS_CANOUT = 2


class SnapshotFlush:
    NO_FLUSH = 0
    FLUSH_SELECTED_ITEM = 1
    FLUSH_AND_ENQ_SAME_CYCLE = 2


class StallCause:
    INT_CANALLOCATE_LOW = 0
    FP_CANALLOCATE_LOW = 1
    VEC_CANALLOCATE_LOW = 2
    VL_CANALLOCATE_LOW = 3
    LSQ_CANACCEPT_LOW = 4
    DOWNSTREAM_READY_LOW = 5
    WALK_STALL = 6


class PayloadHold:
    HELD = 0
    CHANGED_WITHOUT_ACCEPT = 1


class LsqAcceptWait:
    CANACCEPT_HIGH_COMPLETE = 0
    CANACCEPT_LOW_WAIT = 1


class ResetReleaseClass:
    STEADY_STATE = 0
    ASYNC_RESET_BETWEEN_EDGES = 1
    RESET_RELEASE_FIRST_GROUP = 2


# ---------------------------------------------------------------------------
# Traceability records
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class PointSpec:
    """One cover point: exact checkpoint IDs, observation object and scope."""

    group: str
    point: str
    cover: str
    checkpoints: Tuple[str, ...]
    requirements: Tuple[str, ...]
    observation: str
    encoding: str
    status: str = "confirmed"
    note: str = ""


@dataclass(frozen=True)
class GroupSpec:
    """One formal cover group and the sampling contract it belongs to."""

    name: str
    cover: str
    checkpoints: Tuple[str, ...]
    requirements: Tuple[str, ...]
    mode: str
    scope: str
    contract: str


def _spec(group, point, cover, checkpoints, observation, encoding,
          status="confirmed", note=""):
    requirements = tuple(sorted({CHECKPOINTS[cp] for cp in checkpoints}))
    return PointSpec(group, point, cover, tuple(checkpoints), requirements,
                     observation, encoding, status, note)


#: One row per bin-bearing cover point.  observation names the real exported
#: object the monitor must classify; it never names an internal selector as an
#: expected value.
POINT_SPECS: Tuple[PointSpec, ...] = (
    # -- COV-NORMAL ---------------------------------------------------------
    _spec(
        "normal", "accept_lanes", "COV-NORMAL", ("C-INGRESS",),
        "count of io_in_i_valid && io_in_i_ready lanes of one accepted compressed group "
        "(io_in_0..7_valid / io_in_0..7_ready), sampled at posedge clock",
        "1 single lane; 2..7 partial group; 8 full group; 0 is not sampled here (see COV-STALL)",
    ),
    _spec(
        "normal", "src_type_class", "COV-NORMAL", ("C-RAT",),
        "srcType[0]/[1]/[2] classes present in the accepted group "
        "(io_in_i_bits_srcType_0), classified against dispatch.egress psrc_0/1/2",
        "0 int only; 1 fp only; 2 vec only; 3 mixed classes",
    ),
    _spec(
        "normal", "normal_cross_class", "COV-NORMAL", ("C-INGRESS", "C-RAT"),
        "representative cross of accepted-lane count x srcType class for one group",
        "0 full8+mixed; 1 full8+single class; 2 single lane any src; 3 partial multi class",
    ),
    _spec(
        "normal", "egress_field_compare", "COV-NORMAL", ("C-EGRESS",),
        "result of the per-field comparison of dispatch.egress valid/payload against the "
        "independent input/uop mapping model (every valid lane, all fields)",
        "0 all compared fields match; 1 field mismatch (real FAIL, kept as such)",
    ),
    _spec(
        "normal", "rob_advance", "COV-NORMAL", ("C-ROBIDX",),
        "group-tail ROB advance visible through io_out_i_bits_robIdx_* of the next group "
        "(robIdxHead is not exported)",
        "0 no accept/no increment; 1 tail lane 1; 2 tail lanes 2..7; 3 tail lane 8",
    ),
    _spec(
        "normal", "lsq_lane_filter", "COV-NORMAL", ("C-LSQ",),
        "io_toLsqEnqCtrl_req_i_valid filtered by ~fuType[18] on lane0 and "
        "~(fuType[16]&fuOpType[0]) on other lanes, with io_out_0_ready handshake",
        "0 lane0 pass; 1 other lane filter pass; 2 other lane filter drop",
    ),
    _spec(
        "normal", "commit_release_class", "COV-NORMAL", ("C-COMMIT",),
        "io_commitValid_i with io_fpWen_i/io_vecWen_i/io_vlCommits_isCommit_i release class, "
        "observed indirectly via later pdest/pdestVl identity and perf intervals",
        "0 none; 1 fp; 2 vec; 3 vl; 4 integer need_free",
    ),
    _spec(
        "normal", "reset_release_class", "COV-NORMAL", ("C-CLOCK",),
        "reset (async active-high) asserted between clock edges, then release and the first "
        "valid egress robIdx/valid of the next accepted group; table pointers and snapshot "
        "valid stay internal layered probes, never expected values",
        "0 steady state (no reset); 1 async reset between edges; 2 reset release + first valid group",
        note="A valid transaction during reset is an environment precondition, not a functional "
             "counterexample; only the reset baseline and release sequence are binned.",
    ),
    _spec(
        "normal", "vl_bypass_class", "COV-NORMAL", ("C-VL-BYPASS",),
        "psrcVl of slot 1..7 relative to the nearest earlier vlWen slot pdestVl and the VL read "
        "data low 5 bits (io_out_i_bits_psrcVl)",
        "0 no earlier-writer hit; 1 nearest earlier-writer hit; 2 slot0 baseline",
        status="inferred",
        note="R-VL-BYPASS is RTL-inferred; OPEN-RAT-VL-01 asks the design owner whether the "
             "nearest-earlier-writer bypass is a requirement.  Hits here do not prove the rule.",
    ),
    # -- COV-MOVE -----------------------------------------------------------
    _spec(
        "move", "move_result", "COV-MOVE", ("C-MOVE",),
        "io_in_i_bits_isMove together with the 7 registered exception classes: compare "
        "io_out_i_bits_pdest against psrc_0 and the integer allocation request",
        "0 legal move eliminated; 1 move with exception allocates; 2 non-move control",
    ),
    _spec(
        "move", "move_exception_class", "COV-MOVE", ("C-MOVE",),
        "exception classes of io_in_i_bits_exceptionVec_* on a move slot (7 registered "
        "classes, one class per sample, plus multi-class and non-move controls)",
        "0 none; 1..7 single class 0..6; 8 multiple; 9 non-move",
    ),
    _spec(
        "move", "int_alloc_request", "COV-MOVE", ("C-MOVE", "C-ALLOC"),
        "integer free-list allocate request for the same slot, observed through later pdest "
        "identity and the integer perf occupancy interval",
        "0 int alloc excluded; 1 int alloc consumed",
    ),
    # -- COV-FUSION ---------------------------------------------------------
    _spec(
        "fusion", "bypass_distance", "COV-FUSION", ("C-FUSION",),
        "distance from a later slot io_in_j_bits_lsrc_0 to the matching earlier slot "
        "io_in_i_bits_ldest inside one accepted group; psrc_0 of the later slot is compared",
        "0 miss (fallback to RAT data); 1 nearest earlier slot; 2 far (2..7 slots); "
        "3 J/Jr false dependency (group-head to group-tail, must not bypass)",
    ),
    _spec(
        "fusion", "rs2_source", "COV-FUSION", ("C-FUSION", "C-RAT"),
        "io_in_i_bits_fusionInfo selecting psrc_1: rs2FromRs2 -> int read port 1_1, "
        "rs2FromRs1 -> port 1_0, rs2FromZero -> 0",
        "0 rs2FromRs2; 1 rs2FromRs1; 2 rs2FromZero; 3 no fusion override (default path)",
    ),
    _spec(
        "fusion", "fusion_source_class", "COV-FUSION", ("C-FUSION",),
        "srcType class of the later slot that hits an earlier slot destination (bypass only "
        "within the same class)",
        "0 int; 1 fp; 2 vec",
    ),
    _spec(
        "fusion", "fusion_cross_class", "COV-FUSION", ("C-FUSION",),
        "cross of bypass distance and rs2 override presence for one group",
        "0 near hit + rs2 override; 1 near hit + default rs2; 2 far hit + rs2 override; "
        "3 miss fallback",
    ),
    # -- COV-BOUNDARY -------------------------------------------------------
    _spec(
        "boundary", "compress_group_size", "COV-BOUNDARY", ("C-COMPRESS",),
        "number of valid slots of the accepted compressed group "
        "(io_in_0..7_valid and isEntryHeadLane/isEntryTailLane), checked on the exported "
        "firstUop/lastUop/numWB of every lane",
        "1 one-slot group; 2..7 middle size; 8 eight-slot group",
    ),
    _spec(
        "boundary", "exception_zeroing", "COV-BOUNDARY", ("C-COMPRESS",),
        "non-flushPipe exception presence in the group versus the exported "
        "formerNumWB/latterNumWB and the exception slot numWB",
        "0 clean group; 1 non-flushPipe exception -> counts zeroed; 2 flushPipe-only negative control",
    ),
    _spec(
        "boundary", "numwb_correction", "COV-BOUNDARY", ("C-COMPRESS",),
        "numWB==2 cross-mask correction of formerNumWB/latterNumWB on the exported lanes",
        "0 numWB==1 (no correction); 1 numWB==2 corrected; 2 other numWB value",
    ),
    _spec(
        "boundary", "alloc_table_threshold", "COV-BOUNDARY", ("C-CAP",),
        "canAllocate high bit of each free list at the 8-free / 7-free boundary; integer "
        "table capacity 223 is documented, the other three capacities are inferred",
        "0 int 8 free allocate; 1 int 7 free stall; 2 fp inferred; 3 vec inferred; 4 vl inferred",
        status="inferred",
        note="Integer table 223 and the >=8-free threshold are confirmed by the input spec; "
             "fp/vec/vl capacities are inferred and stay under OPEN-CAP-01.",
    ),
    # -- COV-PERF -----------------------------------------------------------
    _spec(
        "perf", "free_regcnt_interval", "COV-PERF", ("C-PERF",),
        "integer freeRegCnt occupancy interval derived from the exported perf interval "
        "indicators (io_perf_*_value) and compared with the independent binning model",
        "0 below 0x37; 1 0x37..0x6E; 2 0x6F..0xA6; 3 above 0xA6",
        note="Only the four documented intervals are modelled.  The other 21 of 25 exported "
             "6-bit perf fields stay gap/inferred under OPEN-PERF-01.",
    ),
    # -- COV-CONFIG ---------------------------------------------------------
    _spec(
        "config", "singlestep_partition", "COV-CONFIG", ("C-CONFIG",),
        "io_singleStep value for one sequence; forceNoCompress changes the compressed group "
        "partition and the firstUop/lastUop/numWB markers",
        "0 singleStep=0 (compression enabled); 1 singleStep=1 (compression disabled)",
    ),
    _spec(
        "config", "config_pair_distinguishability", "COV-CONFIG", ("C-CONFIG",),
        "comparison of the two runs of the same uop sequence that differ only in singleStep",
        "0 the two partitions differ; 1 identical (the requirement is not demonstrated)",
    ),
    # -- COV-RECOVERY -------------------------------------------------------
    _spec(
        "recovery", "redirect_load", "COV-RECOVERY", ("C-REDIRECT", "C-ROBIDX"),
        "io_redirect_valid with io_redirect_bits_robIdx_value/flag/isFormer/level, and "
        "redirect vs canOut in the same cycle; checked through the next accepted group robIdx",
        "0 value+1 load; 1 former+level value load; 2 redirect beats canOut",
    ),
    _spec(
        "recovery", "snapshot_flush", "COV-RECOVERY", ("C-REDIRECT", "C-SNAPSHOT"),
        "io_ratSnpt_flushVec_* item selection with/without a snapshot item and the "
        "same-cycle io_ratSnpt_snptEnq; the 4-entry table state itself is not exported",
        "0 no flush; 1 flush selected item; 2 flush and enqueue in the same cycle",
        note="S-SNP-01/S-SNP-02 remain gap: the snapshot table valid/pointers are internal. "
             "This point only records the legal top-level stimulus class, not table contents.",
    ),
    # -- COV-STALL ----------------------------------------------------------
    _spec(
        "stall", "stall_cause", "COV-STALL", ("C-INGRESS", "C-LSQ"),
        "ready/valid wait condition: per-table canAllocate, walk request, "
        "io_toLsqEnqCtrl_canAccept and io_out_0_ready, sampled while io_in_0_valid stays high",
        "0..3 int/fp/vec/vl canAllocate low; 4 LSQ canAccept low; 5 downstream lane0 ready "
        "low; 6 walk stall",
    ),
    _spec(
        "stall", "payload_hold", "COV-STALL", ("C-INGRESS",),
        "entry payload of every unaccepted lane across a wait cycle",
        "0 payload held; 1 payload changed without accept (a real violation, kept as FAIL)",
    ),
    _spec(
        "stall", "lsq_accept_wait", "COV-STALL", ("C-LSQ",),
        "io_toLsqEnqCtrl_canAccept high/low while exit valid is offered; a low canAccept only "
        "requires waiting and holding, never a completed handshake",
        "0 canAccept high and handshake completes; 1 canAccept low, wait only",
    ),
)


@dataclass(frozen=True)
class SamplingSpec:
    """How one formal group is stimulated, sampled and compared.

    This is the auditable per-group record: legal stimulus entry, sampling
    phase, valid condition, sampling entry point and comparison position.
    It is documentation wired into the model, not evidence that sampling ran.
    """

    group: str
    stimulus: str
    trigger: str
    valid: str
    sampling_entry: str
    comparison: str
    cross_scope: str = ""


SAMPLING_SPECS: Tuple[SamplingSpec, ...] = (
    SamplingSpec(
        "normal",
        "one accepted compressed group offered by the producer through io_in_0..7_valid/ready",
        "posedge clock after the inputs and DUT outputs settle for that cycle",
        "at least one lane has io_in_i_valid && io_in_i_ready; 0 lanes belong to the stall group",
        "monitor classified snapshot -> CoverageSampler.sample('normal', **values)",
        "dispatch.egress payload per field vs the independent input/uop mapping model; ROB "
        "advance vs an independent 8-bit value+flag model",
        "accepted-lane count x srcType class is encoded as normal_cross_class (no CrossDef)",
    ),
    SamplingSpec(
        "move",
        "accepted group whose payload carries isMove, a registered exceptionVec class, or a "
        "non-move control",
        "posedge clock on the accepted group",
        "same accept condition as the normal group; a move slot must carry a legal exceptionVec combo",
        "monitor classified snapshot -> CoverageSampler.sample('move', **values)",
        "exit isMove/pdest and integer free-list identity vs an independent move-elimination model",
    ),
    SamplingSpec(
        "fusion",
        "accepted group with lsrc/ldest candidates in the same group",
        "posedge clock on the accepted group",
        "saved candidate history is not exported; the monitor may only use exported same-group "
        "lsrc/ldest and fusionInfo fields",
        "monitor classified snapshot -> CoverageSampler.sample('fusion', **values)",
        "psrc_1 selection and near/far bypass distance vs an independent RAT/fusion model",
        "hit distance x rs2 override presence is encoded as fusion_cross_class (no CrossDef)",
    ),
    SamplingSpec(
        "boundary",
        "accepted compressed group at 1..8 valid slots, with and without a non-flushPipe exception",
        "posedge clock on the accepted group",
        "accepted group; exception bins require a non-flushPipe class, flushPipe-only is the control",
        "monitor classified snapshot -> CoverageSampler.sample('boundary', **values)",
        "firstUop/lastUop/numWB/formerNumWB/latterNumWB vs an independent compression/count model",
    ),
    SamplingSpec(
        "perf",
        "perf interval update while out of reset",
        "posedge clock on the perf register update",
        "reset released; only the four documented integer occupancy intervals are binned",
        "bind(trigger=RisingEdge(clock), fields={'free_regcnt_interval': perf_field}) or "
        "monitor snapshot -> CoverageSampler.sample('perf', **values)",
        "each interval indicator vs the independent binning model (level/event, not a counter); "
        "the other 21 of 25 fields stay OPEN-PERF-01 gap",
    ),
    SamplingSpec(
        "config",
        "the same uop sequence run once with singleStep=0 and once with singleStep=1",
        "posedge clock during each run; pairwise result at sequence end",
        "both runs use identical inputs except forceNoCompress; any other config change invalidates the pair",
        "monitor classified snapshot -> CoverageSampler.sample('config', **values)",
        "the two compressed partitions vs an independent compression model; the only allowed "
        "difference is forceNoCompress",
    ),
    SamplingSpec(
        "recovery",
        "redirect event and flush-enqueue event while items are in flight",
        "posedge clock of the redirect/flush event",
        "io_redirect_valid and io_ratSnpt_flushVec_* are top-level inputs; snapshot table "
        "valid/pointers are internal probes and never expected values",
        "monitor classified snapshot -> CoverageSampler.sample('recovery', **values)",
        "later-group robIdx/pdest identity vs an independent recovery-point model; table state stays gap",
    ),
    SamplingSpec(
        "stall",
        "a wait cycle with io_in_0_valid high and the group not accepted",
        "posedge clock of each wait cycle",
        "io_in_0_valid high and no accept; canAccept low only requires wait/hold, not completion",
        "monitor classified snapshot -> CoverageSampler.sample('stall', **values)",
        "wait cause and payload hold vs an independent ready/valid model; no completion is required",
    ),
)


def sampling_rows() -> Tuple[Dict[str, Any], ...]:
    """Return the per-group stimulus/phase/valid/entry/comparison records."""
    return tuple(
        {
            "group": spec.group,
            "stimulus": spec.stimulus,
            "trigger": spec.trigger,
            "valid": spec.valid,
            "sampling_entry": spec.sampling_entry,
            "comparison": spec.comparison,
            "cross_scope": spec.cross_scope,
        }
        for spec in SAMPLING_SPECS
    )


def _group_spec(name, cover, mode, scope, contract):
    points = tuple(p for p in POINT_SPECS if p.group == name)
    checkpoints = tuple(dict.fromkeys(cp for p in points for cp in p.checkpoints))
    requirements = tuple(sorted({req for p in points for req in p.requirements}))
    return GroupSpec(name, cover, checkpoints, requirements, mode, scope, contract)


GROUP_SPECS: Tuple[GroupSpec, ...] = (
    _group_spec(
        "normal", "COV-NORMAL", "transaction_level",
        "one sample per accepted compressed group (io_in_i_valid&&ready), plus the "
        "per-field comparison result of that group",
        "rename/normal:COV-NORMAL:C-INGRESS,C-RAT,C-EGRESS,C-ROBIDX,C-COMMIT,C-LSQ,C-CLOCK,C-VL-BYPASS",
    ),
    _group_spec(
        "move", "COV-MOVE", "transaction_level",
        "one sample per accepted group whose payload carries isMove or a non-move control",
        "rename/move:COV-MOVE:C-MOVE,C-ALLOC",
    ),
    _group_spec(
        "fusion", "COV-FUSION", "transaction_level",
        "one sample per accepted group with lsrc/ldest candidates inside the group",
        "rename/fusion:COV-FUSION:C-FUSION,C-RAT",
    ),
    _group_spec(
        "boundary", "COV-BOUNDARY", "transaction_level",
        "one sample per accepted compressed group, including 1-slot and 8-slot boundaries",
        "rename/boundary:COV-BOUNDARY:C-COMPRESS,C-CAP",
    ),
    _group_spec(
        "perf", "COV-PERF", "cycle_level",
        "one sample per observed perf interval update while the DUT is out of reset",
        "rename/perf:COV-PERF:C-PERF",
    ),
    _group_spec(
        "config", "COV-CONFIG", "sequence_level",
        "the singleStep=0 and singleStep=1 runs of the same uop sequence, compared pairwise",
        "rename/config:COV-CONFIG:C-CONFIG",
    ),
    _group_spec(
        "recovery", "COV-RECOVERY", "transaction_level",
        "one sample per redirect event and per flush/enqueue event; snapshot item presence "
        "is taken from the top-level inputs",
        "rename/recovery:COV-RECOVERY:C-REDIRECT,C-ROBIDX,C-SNAPSHOT",
    ),
    _group_spec(
        "stall", "COV-STALL", "cycle_level",
        "one sample per wait cycle where io_in_0_valid is high and the group is not accepted",
        "rename/stall:COV-STALL:C-INGRESS,C-LSQ",
    ),
)


# ---------------------------------------------------------------------------
# Formal cover group definitions
# ---------------------------------------------------------------------------

def _pt(name, bins, description, **kwargs):
    return CoverPointDef(name, bins, description=description, **kwargs)


_NORMAL = CoverGroupDef(
    "normal",
    (
        _pt(
            "accept_lanes",
            {
                "single_lane": Bin.values(1),
                "partial_group": Bin.range(2, 7),
                "full_group": Bin.values(8),
            },
            "COV-NORMAL C-INGRESS accepted-lane count of one accepted compressed group",
        ),
        _pt(
            "src_type_class",
            {
                "int_only": Bin.values(SrcTypeClass.INT_ONLY),
                "fp_only": Bin.values(SrcTypeClass.FP_ONLY),
                "vec_only": Bin.values(SrcTypeClass.VEC_ONLY),
                "mixed": Bin.values(SrcTypeClass.MIXED),
            },
            "COV-NORMAL C-RAT three srcType classes (srcType[0]/[1]/[2]) plus mixed group",
        ),
        _pt(
            "normal_cross_class",
            {
                "full_8_mixed_src": Bin.values(NormalCrossClass.FULL_8_MIXED_SRC),
                "full_8_single_src_class": Bin.values(NormalCrossClass.FULL_8_SINGLE_SRC),
                "single_lane_any_src": Bin.values(NormalCrossClass.SINGLE_LANE_ANY_SRC),
                "partial_multi_class": Bin.values(NormalCrossClass.PARTIAL_MULTI_CLASS),
            },
            "COV-NORMAL C-INGRESS C-RAT representative cross: 8-slot full, single-slot, "
            "partial and mixed srcType",
        ),
        _pt(
            "egress_field_compare",
            {
                "all_fields_match": Bin.values(EgressCompare.ALL_FIELDS_MATCH),
                "field_mismatch": Bin.values(EgressCompare.FIELD_MISMATCH),
            },
            "COV-NORMAL C-EGRESS per-field egress comparison result (every valid lane)",
        ),
        _pt(
            "rob_advance",
            {
                "no_accept_no_increment": Bin.values(RobAdvance.NO_ACCEPT_NO_INCREMENT),
                "tail_1": Bin.values(RobAdvance.TAIL_1),
                "tail_2_to_7": Bin.values(RobAdvance.TAIL_2_TO_7),
                "tail_8": Bin.values(RobAdvance.TAIL_8),
            },
            "COV-NORMAL C-ROBIDX group-tail ROB advance seen through the next group robIdx",
        ),
        _pt(
            "lsq_lane_filter",
            {
                "lane0_pass": Bin.values(LsqLaneFilter.LANE0_PASS),
                "other_lane_filter_pass": Bin.values(LsqLaneFilter.OTHER_LANE_FILTER_PASS),
                "other_lane_filter_drop": Bin.values(LsqLaneFilter.OTHER_LANE_FILTER_DROP),
            },
            "COV-NORMAL C-LSQ lane0 ~fuType[18] and other-lane ~(fuType[16]&fuOpType[0]) filter",
        ),
        _pt(
            "commit_release_class",
            {
                "none": Bin.values(CommitRelease.NONE),
                "fp_release": Bin.values(CommitRelease.FP_RELEASE),
                "vec_release": Bin.values(CommitRelease.VEC_RELEASE),
                "vl_release": Bin.values(CommitRelease.VL_RELEASE),
                "int_need_free": Bin.values(CommitRelease.INT_NEED_FREE),
            },
            "COV-NORMAL C-COMMIT commitValid x fpWen/vecWen/vlCommits release class",
        ),
        _pt(
            "reset_release_class",
            {
                "steady_state": Bin.values(ResetReleaseClass.STEADY_STATE),
                "async_reset_between_edges": Bin.values(
                    ResetReleaseClass.ASYNC_RESET_BETWEEN_EDGES
                ),
                "reset_release_first_group": Bin.values(
                    ResetReleaseClass.RESET_RELEASE_FIRST_GROUP
                ),
            },
            "COV-NORMAL C-CLOCK async reset between edges, release and first valid group baseline",
        ),
        _pt(
            "vl_bypass_class",
            {
                "no_adjacent_hit": Bin.values(VlBypassClass.NO_ADJACENT_HIT),
                "adjacent_hit": Bin.values(VlBypassClass.ADJACENT_HIT),
                "slot0_baseline": Bin.values(VlBypassClass.SLOT0_BASELINE),
            },
            "COV-NORMAL C-VL-BYPASS inferred R-VL-BYPASS (OPEN-RAT-VL-01) nearest-earlier-writer VL bypass",
        ),
    ),
    description="COV-NORMAL: C-INGRESS C-RAT C-EGRESS C-ROBIDX C-COMMIT C-LSQ C-CLOCK C-VL-BYPASS",
)

_MOVE = CoverGroupDef(
    "move",
    (
        _pt(
            "move_result",
            {
                "legal_move_eliminated": Bin.values(MoveResult.LEGAL_MOVE_ELIMINATED),
                "move_with_exception_allocates": Bin.values(MoveResult.MOVE_WITH_EXCEPTION_ALLOCATES),
                "non_move_control": Bin.values(MoveResult.NON_MOVE_CONTROL),
            },
            "COV-MOVE C-MOVE legal move eliminated, move with exception allocates, non-move control",
        ),
        _pt(
            "move_exception_class",
            {
                "no_exception": Bin.values(MoveExceptionClass.NO_EXCEPTION),
                "exc_class_0": Bin.values(MoveExceptionClass.EXC_CLASS_0),
                "exc_class_1": Bin.values(MoveExceptionClass.EXC_CLASS_1),
                "exc_class_2": Bin.values(MoveExceptionClass.EXC_CLASS_2),
                "exc_class_3": Bin.values(MoveExceptionClass.EXC_CLASS_3),
                "exc_class_4": Bin.values(MoveExceptionClass.EXC_CLASS_4),
                "exc_class_5": Bin.values(MoveExceptionClass.EXC_CLASS_5),
                "exc_class_6": Bin.values(MoveExceptionClass.EXC_CLASS_6),
                "multiple_exceptions": Bin.values(MoveExceptionClass.MULTIPLE_EXCEPTIONS),
                "non_move": Bin.values(MoveExceptionClass.NON_MOVE),
            },
            "COV-MOVE C-MOVE the seven registered exception classes, multi-class and non-move",
        ),
        _pt(
            "int_alloc_request",
            {
                "int_alloc_excluded": Bin.values(IntAllocRequest.INT_ALLOC_EXCLUDED),
                "int_alloc_consumed": Bin.values(IntAllocRequest.INT_ALLOC_CONSUMED),
            },
            "COV-MOVE C-MOVE C-ALLOC integer allocate request for the same slot",
        ),
    ),
    description="COV-MOVE: C-MOVE C-ALLOC",
)

_FUSION = CoverGroupDef(
    "fusion",
    (
        _pt(
            "bypass_distance",
            {
                "miss_fallback_rat": Bin.values(BypassDistance.MISS_FALLBACK_RAT),
                "nearest_1": Bin.values(BypassDistance.NEAREST_1),
                "far_2_to_7": Bin.values(BypassDistance.FAR_2_TO_7),
                "false_dependency_no_bypass": Bin.values(BypassDistance.FALSE_DEPENDENCY_NO_BYPASS),
            },
            "COV-FUSION C-FUSION nearest/far hit, miss fallback and J/Jr false dependency",
        ),
        _pt(
            "rs2_source",
            {
                "rs2_from_rs2": Bin.values(Rs2Source.RS2_FROM_RS2),
                "rs2_from_rs1": Bin.values(Rs2Source.RS2_FROM_RS1),
                "rs2_from_zero": Bin.values(Rs2Source.RS2_FROM_ZERO),
                "no_fusion_override": Bin.values(Rs2Source.DEFAULT),
            },
            "COV-FUSION C-FUSION C-RAT fusionInfo rs2FromRs2/rs2FromRs1/rs2FromZero and no-override default path",
        ),
        _pt(
            "fusion_source_class",
            {
                "int_source": Bin.values(FusionSourceClass.INT_SOURCE),
                "fp_source": Bin.values(FusionSourceClass.FP_SOURCE),
                "vec_source": Bin.values(FusionSourceClass.VEC_SOURCE),
            },
            "COV-FUSION C-FUSION srcType class of the bypassing slot (same class only)",
        ),
        _pt(
            "fusion_cross_class",
            {
                "near_hit_rs2_override": Bin.values(FusionCrossClass.NEAR_HIT_RS2_OVERRIDE),
                "near_hit_default_rs2": Bin.values(FusionCrossClass.NEAR_HIT_DEFAULT_RS2),
                "far_hit_rs2_override": Bin.values(FusionCrossClass.FAR_HIT_RS2_OVERRIDE),
                "miss_fallback": Bin.values(FusionCrossClass.MISS_FALLBACK),
            },
            "COV-FUSION C-FUSION cross of hit distance and rs2 override presence",
        ),
    ),
    description="COV-FUSION: C-FUSION C-RAT",
)

_BOUNDARY = CoverGroupDef(
    "boundary",
    (
        _pt(
            "compress_group_size",
            {
                "size_1": Bin.values(CompressGroupSize.SIZE_1),
                "size_2_to_7": Bin.range(CompressGroupSize.SIZE_2_TO_7, 7),
                "size_8": Bin.values(CompressGroupSize.SIZE_8),
            },
            "COV-BOUNDARY C-COMPRESS valid-slot count of the compressed group (1 to 8)",
        ),
        _pt(
            "exception_zeroing",
            {
                "clean_group": Bin.values(ExceptionZeroing.CLEAN_GROUP),
                "non_flush_pipe_zeroed": Bin.values(ExceptionZeroing.NON_FLUSH_PIPE_ZEROED),
                "flush_pipe_only_control": Bin.values(ExceptionZeroing.FLUSH_PIPE_ONLY_CONTROL),
            },
            "COV-BOUNDARY C-COMPRESS non-flushPipe exception zeroing with flushPipe-only control",
        ),
        _pt(
            "numwb_correction",
            {
                "numwb_1": Bin.values(NumWbCorrection.NUMWB_1),
                "numwb_2_corrected": Bin.values(NumWbCorrection.NUMWB_2_CORRECTED),
                "numwb_other": Bin.values(NumWbCorrection.NUMWB_OTHER),
            },
            "COV-BOUNDARY C-COMPRESS numWB==2 former/latter cross-mask correction",
        ),
        _pt(
            "alloc_table_threshold",
            {
                "int_8_free_allocate": Bin.values(AllocTableThreshold.INT_8_FREE_ALLOCATE),
                "int_7_free_stall": Bin.values(AllocTableThreshold.INT_7_FREE_STALL),
                "fp_table_inferred": Bin.values(AllocTableThreshold.FP_TABLE_INFERRED),
                "vec_table_inferred": Bin.values(AllocTableThreshold.VEC_TABLE_INFERRED),
                "vl_table_inferred": Bin.values(AllocTableThreshold.VL_TABLE_INFERRED),
            },
            "COV-BOUNDARY C-CAP canAllocate 8-free/7-free boundary; fp/vec/vl capacities "
            "inferred OPEN-CAP-01",
        ),
    ),
    description="COV-BOUNDARY: C-COMPRESS C-CAP",
)

_PERF = CoverGroupDef(
    "perf",
    (
        _pt(
            "free_regcnt_interval",
            {
                "below_0x37": Bin.values(PerfInterval.BELOW_0X37),
                "range_0x37_to_0x6e": Bin.values(PerfInterval.RANGE_0X37_TO_0X6E),
                "range_0x6f_to_0xa6": Bin.values(PerfInterval.RANGE_0X6F_TO_0XA6),
                "above_0xa6": Bin.values(PerfInterval.ABOVE_0XA6),
            },
            "COV-PERF C-PERF the four documented freeRegCnt occupancy intervals "
            "(<0x37, 0x37..0x6E, 0x6F..0xA6, >0xA6)",
        ),
    ),
    description="COV-PERF: C-PERF four occupancy intervals only (OPEN-PERF-01 keeps the "
                "other 21 perf fields as gap)",
)

_CONFIG = CoverGroupDef(
    "config",
    (
        _pt(
            "singlestep_partition",
            {
                "compression_enabled_singlestep_0": Bin.values(
                    SingleStepPartition.COMPRESSION_ENABLED_SINGLESTEP_0),
                "compression_disabled_singlestep_1": Bin.values(
                    SingleStepPartition.COMPRESSION_DISABLED_SINGLESTEP_1),
            },
            "COV-CONFIG C-CONFIG io_singleStep 0/1 driving forceNoCompress",
        ),
        _pt(
            "config_pair_distinguishability",
            {
                "pair_differs": Bin.values(ConfigPair.PAIR_DIFFERS),
                "pair_identical": Bin.values(ConfigPair.PAIR_IDENTICAL),
            },
            "COV-CONFIG C-CONFIG same uop sequence under singleStep=0/1 is distinguishable",
        ),
    ),
    description="COV-CONFIG: C-CONFIG",
)

_RECOVERY = CoverGroupDef(
    "recovery",
    (
        _pt(
            "redirect_load",
            {
                "value_plus_one": Bin.values(RedirectLoad.VALUE_PLUS_ONE),
                "former_level_value": Bin.values(RedirectLoad.FORMER_LEVEL_VALUE),
                "redirect_beats_canout": Bin.values(RedirectLoad.REDIRECT_BEATS_CANOUT),
            },
            "COV-RECOVERY C-REDIRECT C-ROBIDX redirect load target and redirect-over-canOut",
        ),
        _pt(
            "snapshot_flush",
            {
                "no_flush": Bin.values(SnapshotFlush.NO_FLUSH),
                "flush_selected_item": Bin.values(SnapshotFlush.FLUSH_SELECTED_ITEM),
                "flush_and_enq_same_cycle": Bin.values(SnapshotFlush.FLUSH_AND_ENQ_SAME_CYCLE),
            },
            "COV-RECOVERY C-REDIRECT C-SNAPSHOT flushVec item presence and flush/enqueue "
            "same cycle (table state stays gap)",
        ),
    ),
    description="COV-RECOVERY: C-REDIRECT C-ROBIDX C-SNAPSHOT",
)

_STALL = CoverGroupDef(
    "stall",
    (
        _pt(
            "stall_cause",
            {
                "int_canallocate_low": Bin.values(StallCause.INT_CANALLOCATE_LOW),
                "fp_canallocate_low": Bin.values(StallCause.FP_CANALLOCATE_LOW),
                "vec_canallocate_low": Bin.values(StallCause.VEC_CANALLOCATE_LOW),
                "vl_canallocate_low": Bin.values(StallCause.VL_CANALLOCATE_LOW),
                "lsq_canaccept_low": Bin.values(StallCause.LSQ_CANACCEPT_LOW),
                "downstream_ready_low": Bin.values(StallCause.DOWNSTREAM_READY_LOW),
                "walk_stall": Bin.values(StallCause.WALK_STALL),
            },
            "COV-STALL C-INGRESS C-LSQ wait cause while io_in_0_valid stays high",
        ),
        _pt(
            "payload_hold",
            {
                "held": Bin.values(PayloadHold.HELD),
                "changed_without_accept": Bin.values(PayloadHold.CHANGED_WITHOUT_ACCEPT),
            },
            "COV-STALL C-INGRESS entry payload hold across a not-accepted cycle",
        ),
        _pt(
            "lsq_accept_wait",
            {
                "canaccept_high_complete": Bin.values(LsqAcceptWait.CANACCEPT_HIGH_COMPLETE),
                "canaccept_low_wait": Bin.values(LsqAcceptWait.CANACCEPT_LOW_WAIT),
            },
            "COV-STALL C-LSQ canAccept high completion versus low wait-only",
        ),
    ),
    description="COV-STALL: C-INGRESS C-LSQ",
)

FORMAL_GROUPS: Tuple[CoverGroupDef, ...] = (
    _NORMAL,
    _MOVE,
    _FUSION,
    _BOUNDARY,
    _PERF,
    _CONFIG,
    _RECOVERY,
    _STALL,
)

FORMAL_GROUPS_BY_NAME: Dict[str, CoverGroupDef] = {g.name: g for g in FORMAL_GROUPS}
GROUP_SPECS_BY_NAME: Dict[str, GroupSpec] = {g.name: g for g in GROUP_SPECS}
_POINTS_BY_GROUP: Dict[str, Tuple[PointSpec, ...]] = {
    name: tuple(p for p in POINT_SPECS if p.group == name)
    for name in FORMAL_GROUPS_BY_NAME
}


# ---------------------------------------------------------------------------
# Documented gaps that are not modelled as formal bins
# ---------------------------------------------------------------------------

GAPS: Tuple[Dict[str, str], ...] = (
    {
        "id": "OPEN-PERF-01",
        "scope": "COV-PERF / C-PERF-EXPORT",
        "status": "inferred",
        "source": VERIFICATION_SPEC + "#退出与残余",
        "detail": "25 exported 6-bit io_perf_* fields exist; only the four documented "
                  "occupancy intervals are modelled.  The remaining 21 fields are not "
                  "counted as covered until the consumer semantics (level vs event) and the "
                  "four table thresholds are confirmed.",
        "next_action": "Owner confirms perf field semantics/thresholds; then extend COV-PERF.",
    },
    {
        "id": "OPEN-CAP-01",
        "scope": "C-CAP",
        "status": "inferred",
        "source": DESIGN_SPEC + "#观察点精度",
        "detail": "Integer table capacity 223 and the >=8-free canAllocate threshold are "
                  "confirmed.  fp/vec/vl capacities (224/81/31) are RTL-inferred and conflict "
                  "with the document statement of 223 for all four tables.",
        "next_action": "Read elaborated instance capacities or obtain owner confirmation.",
    },
    {
        "id": "OPEN-RAT-VL-01",
        "scope": "C-VL-BYPASS",
        "status": "inferred",
        "source": DESIGN_SPEC + "#观察点精度",
        "detail": "Nearest-earlier-writer VL bypass on psrcVl is RTL-inferred "
                  "(Rename.sv:9738-9743, 10316-10323); the input spec only states the low 5 bits of the "
                  "VL read data.",
        "next_action": "Design owner confirms whether the bypass is required; the oracle must "
                       "not model only the read port while this is open.",
    },
    {
        "id": "OBS-SNAPSHOT-STATE",
        "scope": "C-SNAPSHOT",
        "status": "gap",
        "source": VERIFICATION_SPEC + "#退出与残余",
        "detail": "The 4-entry snapshot table valid bits and enqueue/dequeue pointers are not "
                  "exported (S-SNP-01/S-SNP-02 gap).  COV-RECOVERY only records the legal "
                  "top-level flush/enqueue stimulus class.",
        "next_action": "Layered observation-only probe or owner-provided export/contract.",
    },
    {
        "id": "OBS-OLD-VEC-PDEST",
        "scope": "C-OLD-VEC-PDEST",
        "status": "gap",
        "source": VERIFICATION_SPEC + "#退出与残余",
        "detail": "The vecOldVdPdest valid trigger condition and the internal RAT old_pdest "
                  "identity are unconfirmed (S-VOP-02 deferred); no formal bin is defined.",
        "next_action": "Owner confirms the trigger condition and an independent RAT model exists.",
    },
    {
        "id": "OPEN-DIFF-01",
        "scope": "C-DIFF-RAT-VL",
        "status": "open",
        "source": VERIFICATION_SPEC + "#退出与残余",
        "detail": "The differential RAT state encoding and the commit-robIdx transform are not "
                  "documented (S-DIF-02 deferred); only width/reset stability is checkable.",
        "next_action": "Obtain the differential RAT protocol or related source.",
    },
)


# ---------------------------------------------------------------------------
# Sampling interface used by the (future) environment / monitor
# ---------------------------------------------------------------------------

def formal_group_definitions() -> Dict[str, CoverGroupDef]:
    """Return the eight formal cover group definitions by name."""
    return dict(FORMAL_GROUPS_BY_NAME)


def instantiate_formal_groups(
    *,
    run_id: Optional[str] = None,
    capture: bool = True,
) -> Tuple[Any, ...]:
    """Instantiate one CoverGroup per formal target, ready for Execution.

    The environment passes the result to Execution(backend, coverage=[...]) and
    its monitor calls build_sample + group.sample.  capture=True registers the
    group with the runner so its counts appear in the functional coverage JSON.
    run_id is forwarded for provenance only.
    """
    groups = []
    for definition in FORMAL_GROUPS:
        spec = GROUP_SPECS_BY_NAME[definition.name]
        groups.append(
            definition.instantiate(
                "rename." + definition.name,
                run_id=run_id,
                contract=spec.contract,
                capture=capture,
            )
        )
    return tuple(groups)


def build_sample(group_name: str, **values: int) -> Dict[str, int]:
    """Validate and return one transaction sample for group_name.

    The key set must be exactly the declared cover points of that group.  A
    missing or unknown key raises instead of silently landing in a default bin.
    Values must be int (not bool) and belong to the documented encoding; a
    value outside the bins is recorded by Toffee as unmatched so the monitor
    can treat it as a defect.
    """
    if group_name not in _POINTS_BY_GROUP:
        raise CoverageModelError(
            "unknown formal coverage group " + repr(group_name) + "; expected one of "
            + repr(sorted(_POINTS_BY_GROUP))
        )
    expected = {p.point for p in _POINTS_BY_GROUP[group_name]}
    given = set(values)
    if given != expected:
        missing = sorted(expected - given)
        extra = sorted(given - expected)
        raise CoverageModelError(
            "sample for group " + repr(group_name) + " must use exactly the declared keys; "
            "missing=" + repr(missing) + " unknown=" + repr(extra)
        )
    for key, value in values.items():
        if isinstance(value, bool) or not isinstance(value, int):
            raise CoverageModelError(
                "sample key " + repr(key) + " must be an int encoding, got "
                + repr(type(value).__name__)
            )
    return dict(values)


# ---------------------------------------------------------------------------
# Planned observation wiring (shape only; the later environment stage runs it)
# ---------------------------------------------------------------------------

def bind_formal_groups(
    groups: Sequence[Any],
    *,
    trigger: Any,
    fields_by_group: Mapping[str, Mapping[str, Any]],
    strategy: str = "auto",
) -> Tuple[Any, ...]:
    """Bind each formal group to its real sampling trigger and fields.

    groups are the objects returned by instantiate_formal_groups().  The
    environment supplies the clock trigger and, per group name, the mapping
    from cover point name to the live DUT signal (or a derived snapshot value).
    The field keys must be exactly the point names accepted by build_sample().
    """
    bound = []
    for definition, group in zip(FORMAL_GROUPS, groups):
        fields = fields_by_group[definition.name]
        group.bind(trigger=trigger, fields=fields, strategy=strategy)
        bound.append(group)
    return tuple(bound)


def coverage_execution(
    backend: Any,
    *,
    trigger: Any,
    fields_by_group: Mapping[str, Mapping[str, Any]],
    run_id: Optional[str] = None,
) -> Any:
    """Register the bound formal groups with Execution(coverage=...).

    This is the planned observation path for the environment stage.  It does
    not run or sample anything by itself; the functional coverage JSON of a
    real RunToffee call is the only evidence that sampling actually happened.
    """
    groups = bind_formal_groups(
        instantiate_formal_groups(run_id=run_id),
        trigger=trigger,
        fields_by_group=fields_by_group,
    )
    return Execution(backend, coverage=list(groups))


class CoverageSampler:
    """Monitor-facing sampling entry for real transaction snapshots.

    A monitor that classifies a real snapshot calls sample(group_name, **values)
    from the same consumer path where it compares fields.  build_sample()
    enforces the exact key set, and the Toffee report records bin hits and
    unmatched values.  This class only shapes the call; the coverage-
    declaration stage does not instantiate or sample any formal group.
    """

    def __init__(self, *, run_id: Optional[str] = None, capture: bool = True) -> None:
        instances = instantiate_formal_groups(run_id=run_id, capture=capture)
        self._groups: Dict[str, Any] = {
            definition.name: instance
            for definition, instance in zip(FORMAL_GROUPS, instances)
        }

    def group(self, group_name: str) -> Any:
        return self._groups[group_name]

    def sample(self, group_name: str, **values: int) -> Any:
        sample = build_sample(group_name, **values)
        return self._groups[group_name].sample(sample)

    def reports(self) -> Dict[str, Any]:
        return {name: group.report() for name, group in self._groups.items()}


def unmatched_total(report: Mapping[str, Any]) -> int:
    """Return the number of samples that matched no documented bin.

    report is CoverGroup.report().  Unmatched samples are wiring defects: they
    must never be interpreted as coverage of any behaviour.
    """
    total = 0
    for point in report.get("points", ()):
        total += int(point.get("unmatched", 0))
    return total


def traceability_rows() -> Tuple[Dict[str, Any], ...]:
    """Return requirement -> checkpoint -> coverage item -> sampling rows."""
    rows = []
    for spec in POINT_SPECS:
        rows.append(
            {
                "group": spec.group,
                "cover": spec.cover,
                "point": spec.point,
                "checkpoints": spec.checkpoints,
                "requirements": spec.requirements,
                "observation": spec.observation,
                "encoding": spec.encoding,
                "status": spec.status,
                "note": spec.note,
                "instance": "rename." + spec.group,
            }
        )
    return tuple(rows)


# ---------------------------------------------------------------------------
# Auxiliary self-check group (capture=False, never functional credit)
# ---------------------------------------------------------------------------

SELFTEST_GROUP = CoverGroupDef(
    "selftest",
    (
        CoverPointDef(
            "probe_value",
            {
                "zero": Bin.values(0),
                "one": Bin.values(1),
                "two_to_three": Bin.range(2, 3),
            },
            description="auxiliary sampling self-check only; not a DUT behaviour bin",
        ),
    ),
    description="capture=False auxiliary group: proves the Toffee sample/report surface "
                "used by coverage.py; never counted as functional coverage",
)


def instantiate_selftest_group(instance: str = "rename.selftest.aux") -> Any:
    """Instantiate the auxiliary group with capture=False (no run capture)."""
    return SELFTEST_GROUP.instantiate(instance, capture=False)
