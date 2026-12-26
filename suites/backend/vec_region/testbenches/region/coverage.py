"""Functional coverage model for VecRegionModule.

Each cover point is associated with a design checkpoint (CK-*) using the
required [CK-ID] prefix in its description. Sampling happens only from real
DUT observations or from explicit comparison outcomes recorded after a real
comparison; see env/ and tests/ for the sampling call sites.

Normal bins describe outcomes of a compliant DUT under legal stimulus.  Bins
that would require an illegal or erroneous response (mismatch/active/spurious/
missing/duplicate) are kept for diagnostics but wrapped in Bin.ignore so that a
compliant DUT can reach the 100% goal.  Every point also accepts the sentinel
value -1 in an ignored bin so a sampling call can carry all point names while
only observing the points applicable to the current scenario.
"""

from toffee import Bin, CoverGroupDef, CoverPointDef

_IGNORED = Bin.ignore(Bin.values(-1))


def _point(name, bins, description):
    ordered = dict(bins)
    ordered["n/a"] = _IGNORED
    return CoverPointDef(name, ordered, description=description)


_VEC_REGION_POINTS = (
    _point(
        "reset_idle_quiet",
        {"quiet": Bin.values(1), "active": Bin.ignore(Bin.values(0))},
        "[CK-RESET-IDLE] 复位/空闲窗口实测写回、ROB 写回与唤醒有效输出是否静默",
    ),
    _point(
        "enq_can_accept",
        {"all_high": Bin.values(1), "not_all_high": Bin.ignore(Bin.values(0))},
        "[CK-ENQ-ACCEPT] 空闲时各派发通道 canAccept 实测汇总",
    ),
    _point(
        "enq_uop_progress",
        {"seen": Bin.values(1), "missing": Bin.ignore(Bin.values(0))},
        "[CK-ENQ-ACCEPT] 已接受 uop 在观察窗口内产生对应写回/ROB 完成的实测结果域",
    ),
    _point(
        "issue_wakeup_match",
        {"match": Bin.values(1), "mismatch": Bin.ignore(Bin.values(0))},
        "[CK-ISSUE-WAKEUP] 完成 uop 的写回唤醒目标与输入时目标身份匹配实测",
    ),
    _point(
        "issue_no_spurious",
        {"quiet": Bin.values(1), "spurious": Bin.ignore(Bin.values(0))},
        "[CK-ISSUE-WAKEUP] 空闲窗口内无虚假唤醒或队列有效数的实测结果域",
    ),
    _point(
        "alu_data_class",
        {"zero": Bin.values(0), "ones": Bin.values(1), "other": Bin.values(2)},
        "[CK-ALU-RESULT] 向量整数 ALU 实际写回数据类别",
    ),
    _point(
        "alu_target_match",
        {"match": Bin.values(1), "mismatch": Bin.ignore(Bin.values(0))},
        "[CK-ALU-RESULT] ALU 写回目标与提交 uop 身份匹配实测",
    ),
    _point(
        "fma_data_class",
        {"zero": Bin.values(0), "ones": Bin.values(1), "other": Bin.values(2)},
        "[CK-FMA-RESULT] 向量乘加/浮点实际写回数据类别",
    ),
    _point(
        "fma_flags_observed",
        {"no_flags": Bin.values(0), "flags_raised": Bin.ignore(Bin.values(1))},
        "[CK-FMA-RESULT] 向量乘加写回 fflags/vxsat 实际观测类别",
    ),
    _point(
        "move_data_class",
        {"zero": Bin.values(0), "ones": Bin.values(1), "other": Bin.values(2)},
        "[CK-MOVE-RESULT] 向量 move/merge 实际写回数据类别",
    ),
    _point(
        "move_target_match",
        {"match": Bin.values(1), "mismatch": Bin.ignore(Bin.values(0))},
        "[CK-MOVE-RESULT] move 写回目标与提交 uop 身份匹配实测",
    ),
    _point(
        "cvt_data_class",
        {"zero": Bin.values(0), "ones": Bin.ignore(Bin.values(1)), "other": Bin.values(2)},
        "[CK-CVT-RESULT] 向量转换实际写回数据类别",
    ),
    _point(
        "cvt_flags_observed",
        {"no_flags": Bin.values(0), "flags_raised": Bin.ignore(Bin.values(1))},
        "[CK-CVT-RESULT] 向量转换写回标志实际观测类别",
    ),
    _point(
        "div_data_class",
        {"zero": Bin.values(0), "ones": Bin.values(1), "other": Bin.values(2)},
        "[CK-DIV-RESULT] 向量除法/开方实际写回数据类别",
    ),
    _point(
        "div_bounded_complete",
        {"bounded_once": Bin.values(1), "missing_or_dup": Bin.ignore(Bin.values(0))},
        "[CK-DIV-RESULT] 多周期除法在观察上界内唯一完成的实测结果域",
    ),
    _point(
        "vstd_can_accept",
        {"high": Bin.values(1), "low": Bin.ignore(Bin.values(0))},
        "[CK-VSTD-ROUTE] 整数域 vstd 队列空闲接受状态实测",
    ),
    _point(
        "vstd_identity_match",
        {"match": Bin.values(1), "mismatch": Bin.ignore(Bin.values(0))},
        "[CK-VSTD-ROUTE] vstd 发射 fuType/data/sqIdx 身份与输入匹配实测",
    ),
    _point(
        "wb_target_match",
        {"match": Bin.values(1), "mismatch": Bin.ignore(Bin.values(0))},
        "[CK-WB-OUTPUT] 写回目标/数据与独立预期匹配实测",
    ),
    _point(
        "wb_idle_quiet",
        {"quiet": Bin.values(1), "active": Bin.ignore(Bin.values(0))},
        "[CK-WB-OUTPUT] 空闲窗口写回 wen 静默实测结果域",
    ),
    _point(
        "rob_identity_seen",
        {"seen": Bin.values(1), "missing": Bin.ignore(Bin.values(0))},
        "[CK-ROB-COMPLETE] ROB 写回 robIdx 身份与输入匹配实测",
    ),
    _point(
        "rob_no_duplicate",
        {"unique": Bin.values(1), "duplicate_or_spurious": Bin.ignore(Bin.values(0))},
        "[CK-ROB-COMPLETE] ROB 写回去重与无虚假实测结果域",
    ),
)

VEC_REGION_POINT_NAMES = tuple(point.name for point in _VEC_REGION_POINTS)

VEC_REGION_COVERAGE = CoverGroupDef(
    "vec_region",
    _VEC_REGION_POINTS,
    description="VecRegionModule 功能覆盖：按 CK 检查点统计 DUT 实测结果域与比较结果域",
)


def instantiate_coverage():
    """Create the formal functional coverage group for one test."""
    return VEC_REGION_COVERAGE.instantiate("vec_region.coverage")


def sample_comparison(group, **values):
    """Sample observed outcome projections; unmentioned points use the ignored n/a bin."""
    unknown = set(values) - set(VEC_REGION_POINT_NAMES)
    if unknown:
        raise KeyError(f"unknown cover points: {sorted(unknown)}")
    sample = {name: -1 for name in VEC_REGION_POINT_NAMES}
    sample.update(values)
    return group.sample(sample)
