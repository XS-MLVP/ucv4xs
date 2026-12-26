"""Functional coverage model for PTWFilterEntry_3.

Traceability
------------
Formal groups cover every confirmed requirement that owns ``planned`` matrix
units in ``docs/spec/verification/PTWFilterEntry_3.md``:

* FG-ALLOC / REQ-DEDUP / CK-ALLOC
* FG-ALLOC / REQ-CAP / CK-CAP
* FG-ISSUE / REQ-ISSUE / CK-ISSUE
* FG-RESP / REQ-RESP-S1 / CK-RETURN
* FG-CONTROL / REQ-FLUSH / CK-FLUSH
* FG-CONTROL / REQ-RESET / CK-RESET

Requirements whose fine-grained behavior still depends on the missing parent
design documents (``REQ-ISSUE-ORDER``, ``REQ-RESP-MODES``,
``REQ-RESP-FLAGS``, ``REQ-ENQ-SUPPRESS``, ``REQ-CROSS-LANE``,
``REQ-SAME-CYCLE``) remain ``gap``/``deferred`` in the verification
specification and are deliberately not formal coverage targets.  They are
represented only by ``capture=False`` diagnostic groups with ``weight=0``
points, which can be used later to record observed values without claiming
formal hit or lowering any goal.

Sampling
--------
All groups are sampled manually from immutable transaction snapshots captured
by the monitor/environment after the real DUT output for the observed event has
been read.  The ``sample_*`` helpers below are the declared sampling entry
points; each group uses only ``CoverGroup.sample`` (no signal bind).  The
environment must call them from its single monitor/checker consumption path,
in the same pass that performs the comparison, so a hit cannot be produced by
a planned stimulus alone.

Sampling conditions and comparison locations (wired in env/checker later)
-------------------------------------------------------------------------
* CK-ALLOC / REQ-DEDUP: sample on a real accepted issue edge
  (``io_ptw_req_0_valid && io_ptw_req_0_ready`` at a rising edge), on observing
  a duplicate same-key input that produces no second issue, and on a matching
  response edge for retained attributes; compare with ``ut_check`` units
  M-ALLOC-A-ONCE / M-ALLOC-A-FIRST-GPA / M-ALLOC-DIFF-MODE /
  M-ALLOC-PREFETCH-ATTR / M-ALLOC-EACH-LANE.
* CK-CAP / REQ-CAP: sample on the allocation attempt at group-empty, last-slot
  and overflow boundaries and on the release-same-cycle / next-cycle retry
  observations; compare with M-CAP-L0/L1/L2-LIMIT, M-CAP-L0/L1/L2-OVERFLOW,
  M-CAP-SAME-CYCLE-SUPPRESS and M-CAP-NEXT-CYCLE-ACCEPT.
* CK-ISSUE / REQ-ISSUE: sample on each ready-low wait cycle and each real
  issue handshake / duplicate-input / post-release retry observation; compare
  with M-ISSUE-WAIT-NO-TXN, M-ISSUE-LOW-CANDIDATE, M-ISSUE-CONTINUOUS,
  M-ISSUE-NO-REISSUE and M-ISSUE-REISSUE-AFTER-RESP.
* CK-RETURN / REQ-RESP-S1: sample on each response edge after reading
  ``io_refill`` and on each accepted retry after release; compare with
  M-RETURN-WRONG-ASID, M-RETURN-CORRECT, M-RETURN-REISSUE, M-RETURN-GLOBAL,
  M-RETURN-VALIDIDX-NEIGHBOR, M-RETURN-VALIDIDX-CORRECT, M-RETURN-UNSENT-HIT
  and M-RETURN-UNSENT-NOT-ISSUED.
* CK-FLUSH / REQ-FLUSH: sample immediately before the flush edge (sent/pending
  entries and pre-edge candidate), after the edge (old-key issue count) and
  after flush release (new-key acceptance); compare with
  M-FLUSH-PRE-EDGE-CANDIDATE, M-FLUSH-CLEAR-OLD and M-FLUSH-RESUME-NEW.
* CK-RESET / REQ-RESET: sample while reset is held high (combinational valid),
  in the idle cycle after release, for old-key issue count and for new-key
  acceptance; compare with M-RESET-ASYNC-CLEAR, M-RESET-IDLE-AFTER-RELEASE
  and M-RESET-NEW-ACCEPT.

``FORMAL_COVERAGE_GROUPS`` instantiates every formal group once for the real
DUT run.  ``FunctionalCoverageSampler`` is called from the environment's single
per-cycle comparison path (pre-edge DUT snapshot plus independent model
expectation).  Selftest cases disable the sampler in the fixture so functional
credit only comes from real DUT scenario comparisons.
"""

from dataclasses import replace

from toffee import Bin, CoverGroupDef, CoverPointDef, CrossDef


# ---------------------------------------------------------------------------
# FG-ALLOC / REQ-DEDUP / CK-ALLOC
# ---------------------------------------------------------------------------

REQ_DEDUP_ACCEPT = CoverGroupDef(
    "REQ-DEDUP-ACCEPT",
    (
        CoverPointDef(
            "lane",
            {"lane0": Bin.values(0), "lane1": Bin.values(1), "lane2": Bin.values(2)},
            description="[CK-ALLOC] 实际成交请求的来源路号（各路首发，M-ALLOC-EACH-LANE）",
        ),
        CoverPointDef(
            "s2xlate",
            {
                "mode0": Bin.values(0),
                "mode1": Bin.values(1),
                "mode2": Bin.values(2),
                "mode3": Bin.values(3),
            },
            description="[CK-ALLOC] 实际成交请求的 s2xlate 编码（按模式统计）",
        ),
    ),
    description="FG-ALLOC / REQ-DEDUP / CK-ALLOC：按路与按 s2xlate 模式统计真实成交请求。",
)

REQ_DEDUP_OUTCOME = CoverGroupDef(
    "REQ-DEDUP-OUTCOME",
    (
        CoverPointDef(
            "dedup_outcome",
            {
                "single_issue": Bin.values("single_issue"),
                "same_key_merged": Bin.values("same_key_merged"),
                "diff_mode_separate": Bin.values("diff_mode_separate"),
            },
            description="[CK-ALLOC] 去重结果：首发成交、同键合并只成交一次、异模式独立成交（M-ALLOC-A-ONCE / M-ALLOC-DIFF-MODE）",
        ),
    ),
    description="FG-ALLOC / REQ-DEDUP / CK-ALLOC：同键合并与异模式不合并的实际观察结果。",
)

REQ_DEDUP_ATTR = CoverGroupDef(
    "REQ-DEDUP-ATTR",
    (
        CoverPointDef(
            "retained_attr",
            {
                "getgpa_1": Bin.values("getgpa_1"),
                "fromhw_1": Bin.values("fromhw_1"),
                "getgpa_0_fromhw_0": Bin.values("getgpa_0_fromhw_0"),
                "both_1": Bin.values("both_1"),
            },
            description="[CK-ALLOC] 匹配响应返回首笔保留属性（M-ALLOC-A-FIRST-GPA / M-ALLOC-PREFETCH-ATTR）",
        ),
    ),
    description="FG-ALLOC / REQ-DEDUP / CK-ALLOC：首笔 getGpa / fromHwPrefetch 属性保留的响应观察。",
)


# ---------------------------------------------------------------------------
# FG-ALLOC / REQ-CAP / CK-CAP
# ---------------------------------------------------------------------------

REQ_CAP_BOUNDARY = CoverGroupDef(
    "REQ-CAP-BOUNDARY",
    (
        CoverPointDef(
            "lane",
            {"lane0": Bin.values(0), "lane1": Bin.values(1), "lane2": Bin.values(2)},
            description="[CK-CAP] 容量边界观察所属输入路（槽 0-4 / 5-9 / 10-15）",
        ),
        CoverPointDef(
            "capacity_boundary",
            {
                "empty": Bin.values("empty"),
                "last_slot": Bin.values("last_slot"),
                "overflow": Bin.values("overflow"),
            },
            description="[CK-CAP] 组空、末槽与溢出的容量边界（M-CAP-L*-LIMIT / M-CAP-L*-OVERFLOW）",
        ),
        CoverPointDef(
            "accepted",
            {"suppressed": Bin.values(0), "accepted": Bin.values(1)},
            description="[CK-CAP] 边界请求的实际接受或抑制结果",
        ),
    ),
    (
        CrossDef(
            "lane_x_capacity",
            ("lane", "capacity_boundary"),
            description="[CK-CAP] 三路容量 5/5/6 × 空/末槽/溢出组合",
        ),
    ),
    description="FG-ALLOC / REQ-CAP / CK-CAP：各路容量边界与接受结果，观察实际成交序列。",
)

REQ_CAP_RETRY = CoverGroupDef(
    "REQ-CAP-RETRY",
    (
        CoverPointDef(
            "release_retry",
            {
                "same_cycle_suppress": Bin.values("same_cycle_suppress"),
                "next_cycle_accept": Bin.values("next_cycle_accept"),
            },
            description="[CK-CAP] 释放与同拍新键被抑制、下一拍重试被接受（M-CAP-SAME-CYCLE-SUPPRESS / M-CAP-NEXT-CYCLE-ACCEPT）",
        ),
        CoverPointDef(
            "accepted",
            {"suppressed": Bin.values(0), "accepted": Bin.values(1)},
            description="[CK-CAP] 释放同拍与新拍重试的实际接受结果",
        ),
    ),
    description="FG-ALLOC / REQ-CAP / CK-CAP：释放后同拍抑制与下一拍重试成交。",
)


# ---------------------------------------------------------------------------
# FG-ISSUE / REQ-ISSUE / CK-ISSUE
# ---------------------------------------------------------------------------

REQ_ISSUE = CoverGroupDef(
    "REQ-ISSUE",
    (
        CoverPointDef(
            "issue_outcome",
            {
                "wait_no_txn": Bin.values("wait_no_txn"),
                "low_candidate_selected": Bin.values("low_candidate_selected"),
                "continuous_issue": Bin.values("continuous_issue"),
                "no_reissue_before_resp": Bin.values("no_reissue_before_resp"),
                "reissue_after_resp": Bin.values("reissue_after_resp"),
            },
            description="[CK-ISSUE] 等待不成交、低槽候选重选、连续成交、未返回不重复成交与释放后重投（M-ISSUE-*）",
        ),
        CoverPointDef(
            "ready",
            {"low": Bin.values(0), "high": Bin.values(1)},
            description="[CK-ISSUE] 观察沿 io_ptw_req_0_ready 电平",
        ),
    ),
    description="FG-ISSUE / REQ-ISSUE / CK-ISSUE：发送仲裁、背压与成交义务，观察真实 valid&&ready 沿。",
)


# ---------------------------------------------------------------------------
# FG-RESP / REQ-RESP-S1 / CK-RETURN
# ---------------------------------------------------------------------------

REQ_RESP_S1 = CoverGroupDef(
    "REQ-RESP-S1",
    (
        CoverPointDef(
            "response_class",
            {
                "wrong_asid_reject": Bin.values("wrong_asid_reject"),
                "correct_asid_hit": Bin.values("correct_asid_hit"),
                "global_exempt_hit": Bin.values("global_exempt_hit"),
                "valididx_neighbor_reject": Bin.values("valididx_neighbor_reject"),
                "valididx_correct_hit": Bin.values("valididx_correct_hit"),
                "unsent_hit": Bin.values("unsent_hit"),
            },
            description="[CK-RETURN] 模式 0 响应分类：错 ASID 拒绝、正确 ASID/global/valididx 命中、邻位失配与未发命中（M-RETURN-*）",
        ),
        CoverPointDef(
            "refill",
            {"no": Bin.values(0), "yes": Bin.values(1)},
            description="[CK-RETURN] 响应沿 io_refill 实际取值（拒绝为 0、命中为 1）",
        ),
    ),
    description="FG-RESP / REQ-RESP-S1 / CK-RETURN：模式 0 响应匹配、global 豁免、valididx 子页与未发释放。",
)

REQ_RESP_S1_RETRY = CoverGroupDef(
    "REQ-RESP-S1-RETRY",
    (
        CoverPointDef(
            "retry_result",
            {"accepted_after_release": Bin.values("accepted_after_release")},
            description="[CK-RETURN] 响应释放后同键重投再次成交（M-RETURN-REISSUE）",
        ),
    ),
    description="FG-RESP / REQ-RESP-S1 / CK-RETURN：释放后重投成交观察。",
)


# ---------------------------------------------------------------------------
# FG-CONTROL / REQ-FLUSH / CK-FLUSH
# ---------------------------------------------------------------------------

REQ_FLUSH_PRE = CoverGroupDef(
    "REQ-FLUSH-PRE",
    (
        CoverPointDef(
            "sent_present",
            {"present": Bin.values(1)},
            description="[CK-FLUSH] flush 沿前存在已发送占用条目（M-FLUSH-PRE-EDGE-CANDIDATE 前置）",
        ),
        CoverPointDef(
            "pending_present",
            {"present": Bin.values(1)},
            description="[CK-FLUSH] flush 沿前存在待发送占用条目",
        ),
        CoverPointDef(
            "pre_edge_candidate",
            {"visible": Bin.values(1)},
            description="[CK-FLUSH] flush 沿前组合输出仍可见旧候选（M-FLUSH-PRE-EDGE-CANDIDATE）",
        ),
    ),
    description="FG-CONTROL / REQ-FLUSH / CK-FLUSH：flush 沿前已发/待发条目与旧候选可见性。",
)

REQ_FLUSH_POST = CoverGroupDef(
    "REQ-FLUSH-POST",
    (
        CoverPointDef(
            "old_issue_after_flush",
            {"cleared": Bin.values(0)},
            description="[CK-FLUSH] flush 采样沿后旧已发/待发键不再成交（M-FLUSH-CLEAR-OLD）",
        ),
    ),
    description="FG-CONTROL / REQ-FLUSH / CK-FLUSH：flush 沿后旧占用清除的实际成交观察。",
)

REQ_FLUSH_RESUME = CoverGroupDef(
    "REQ-FLUSH-RESUME",
    (
        CoverPointDef(
            "resume_accept",
            {"accepted": Bin.values(1)},
            description="[CK-FLUSH] flush 解除后重新呈现的新键被接受并成交（M-FLUSH-RESUME-NEW）",
        ),
    ),
    description="FG-CONTROL / REQ-FLUSH / CK-FLUSH：flush 解除后新键恢复成交。",
)


# ---------------------------------------------------------------------------
# FG-CONTROL / REQ-RESET / CK-RESET
# ---------------------------------------------------------------------------

REQ_RESET_DURING = CoverGroupDef(
    "REQ-RESET-DURING",
    (
        CoverPointDef(
            "during_reset_valid",
            {"no_request": Bin.values(0)},
            description="[CK-RESET] 异步复位保持期间 io_ptw_req_0_valid=0（M-RESET-ASYNC-CLEAR）",
        ),
    ),
    description="FG-CONTROL / REQ-RESET / CK-RESET：异步复位期间组合请求输出观察。",
)

REQ_RESET_IDLE = CoverGroupDef(
    "REQ-RESET-IDLE",
    (
        CoverPointDef(
            "idle_after_release_txn",
            {"no_txn": Bin.values(0)},
            description="[CK-RESET] 复位释放后空拍无请求、无成交（M-RESET-IDLE-AFTER-RELEASE）",
        ),
    ),
    description="FG-CONTROL / REQ-RESET / CK-RESET：复位释放后空拍观察。",
)

REQ_RESET_OLD = CoverGroupDef(
    "REQ-RESET-OLD",
    (
        CoverPointDef(
            "old_issue_after_reset",
            {"cleared": Bin.values(0)},
            description="[CK-RESET] 复位后旧占用键不再成交（M-RESET-ASYNC-CLEAR 清除结果）",
        ),
    ),
    description="FG-CONTROL / REQ-RESET / CK-RESET：复位清除旧占用的实际成交观察。",
)

REQ_RESET_NEW = CoverGroupDef(
    "REQ-RESET-NEW",
    (
        CoverPointDef(
            "new_key_accept",
            {"accepted": Bin.values(1)},
            description="[CK-RESET] 复位释放后新键可接受并成交（M-RESET-NEW-ACCEPT）",
        ),
    ),
    description="FG-CONTROL / REQ-RESET / CK-RESET：复位恢复后新键成交。",
)


# ---------------------------------------------------------------------------
# Diagnostic (capture=False, goal=0) groups for inferred / gap checkpoints.
# These never contribute formal functional coverage hits or goals.
# ---------------------------------------------------------------------------

DIAG_ISSUE_ORDER = CoverGroupDef(
    "DIAG-REQ-ISSUE-ORDER",
    (
        CoverPointDef(
            "observed_rule",
            {
                "lowest_slot_candidate": Bin.values("lowest_slot_candidate"),
                "new_after_edge": Bin.values("new_after_edge"),
                "unsent_release_no_issue": Bin.values("unsent_release_no_issue"),
                "reissue_enters_candidate": Bin.values("reissue_enters_candidate"),
            },
            description="[CK-ISSUE-ORDER] 诊断：仅 RTL 推断的最低槽候选/sent 生命周期实际观察（M-ORDER-*，gap）",
        ),
    ),
    goal=0.0,
    description="辅助诊断组（capture=False，不参与正式目标）：FG-ISSUE / REQ-ISSUE-ORDER inferred。",
)

DIAG_STAGE = CoverGroupDef(
    "DIAG-REQ-RESP-MODES",
    (
        CoverPointDef(
            "observed_mode",
            {
                "mode0": Bin.values(0),
                "mode1": Bin.values(1),
                "mode2": Bin.values(2),
                "mode3": Bin.values(3),
            },
            description="[CK-STAGE] 诊断：模式 0/1/2/3 响应实际匹配观察（M-STAGE-*，gap）",
        ),
        CoverPointDef(
            "hit_kind",
            {
                "single_hit": Bin.values("single_hit"),
                "multi_hit": Bin.values("multi_hit"),
                "s1_ignored_mode2": Bin.values("s1_ignored_mode2"),
            },
            description="[CK-STAGE] 诊断：单命中、多命中与模式 2 忽略一级 tag 的实际观察",
        ),
    ),
    goal=0.0,
    description="辅助诊断组（capture=False，不参与正式目标）：FG-RESP / REQ-RESP-MODES inferred。",
)

DIAG_FLAGS = CoverGroupDef(
    "DIAG-REQ-RESP-FLAGS",
    (
        CoverPointDef(
            "refill",
            {"no": Bin.values(0), "yes": Bin.values(1)},
            description="[CK-FLAGS] 诊断：响应拍 io_refill 实际值",
        ),
        CoverPointDef(
            "getgpa",
            {"no": Bin.values(0), "yes": Bin.values(1)},
            description="[CK-FLAGS] 诊断：响应拍 io_getGpa 实际值",
        ),
        CoverPointDef(
            "fromhw",
            {"no": Bin.values(0), "yes": Bin.values(1)},
            description="[CK-FLAGS] 诊断：响应拍 io_fromHwPrefetch 实际值",
        ),
        CoverPointDef(
            "match_kind",
            {
                "hit": Bin.values("hit"),
                "miss": Bin.values("miss"),
                "no_resp": Bin.values("no_resp"),
                "multi_hit": Bin.values("multi_hit"),
                "stale_attr": Bin.values("stale_attr"),
            },
            description="[CK-FLAGS] 诊断：命中、未命中、无响应、多命中与槽 0 旧属性实际观察（M-FLAGS-*，gap）",
        ),
    ),
    goal=0.0,
    description="辅助诊断组（capture=False，不参与正式目标）：FG-RESP / REQ-RESP-FLAGS inferred。",
)

DIAG_SUPPRESS = CoverGroupDef(
    "DIAG-REQ-ENQ-SUPPRESS",
    (
        CoverPointDef(
            "outcome",
            {
                "same_key_suppressed": Bin.values("same_key_suppressed"),
                "mismatch_key_accepted": Bin.values("mismatch_key_accepted"),
                "retry_accepted": Bin.values("retry_accepted"),
            },
            description="[CK-SUPPRESS] 诊断：同拍响应键抑制、不匹配键接受与重投成交实际观察（M-SUPPRESS-*，gap）",
        ),
    ),
    goal=0.0,
    description="辅助诊断组（capture=False，不参与正式目标）：FG-ALLOC / REQ-ENQ-SUPPRESS inferred。",
)

DIAG_XLANE = CoverGroupDef(
    "DIAG-REQ-CROSS-LANE",
    (
        CoverPointDef(
            "outcome",
            {
                "shared_attr_lowest": Bin.values("shared_attr_lowest"),
                "existing_no_overwrite": Bin.values("existing_no_overwrite"),
                "diff_mode_separate": Bin.values("diff_mode_separate"),
                "lowfull_drop": Bin.values("lowfull_drop"),
                "lowfull_retry": Bin.values("lowfull_retry"),
            },
            description="[CK-XLANE] 诊断：同拍跨路同键共享属性、已有不覆盖、异模式、低号路满丢弃与重投实际观察（M-XLANE-*，gap）",
        ),
    ),
    goal=0.0,
    description="辅助诊断组（capture=False，不参与正式目标）：FG-ALLOC / REQ-CROSS-LANE inferred。",
)

DIAG_SAME_CYCLE = CoverGroupDef(
    "DIAG-REQ-SAME-CYCLE",
    (
        CoverPointDef(
            "outcome",
            {
                "flush_same_cycle_not_saved": Bin.values("flush_same_cycle_not_saved"),
                "resp_same_cycle_rekey": Bin.values("resp_same_cycle_rekey"),
                "multihit_clear": Bin.values("multihit_clear"),
                "full_next_retry": Bin.values("full_next_retry"),
            },
            description="[CK-SAME-CYCLE] 诊断：flush/响应同拍新键、多命中清除与组满下一拍重试实际观察（M-SAMECYCLE-*，gap）",
        ),
    ),
    goal=0.0,
    description="辅助诊断组（capture=False，不参与正式目标）：FG-CONTROL / REQ-SAME-CYCLE inferred。",
)


FORMAL_GROUP_DEFS = {
    "REQ-DEDUP-ACCEPT": REQ_DEDUP_ACCEPT,
    "REQ-DEDUP-OUTCOME": REQ_DEDUP_OUTCOME,
    "REQ-DEDUP-ATTR": REQ_DEDUP_ATTR,
    "REQ-CAP-BOUNDARY": REQ_CAP_BOUNDARY,
    "REQ-CAP-RETRY": REQ_CAP_RETRY,
    "REQ-ISSUE": REQ_ISSUE,
    "REQ-RESP-S1": REQ_RESP_S1,
    "REQ-RESP-S1-RETRY": REQ_RESP_S1_RETRY,
    "REQ-FLUSH-PRE": REQ_FLUSH_PRE,
    "REQ-FLUSH-POST": REQ_FLUSH_POST,
    "REQ-FLUSH-RESUME": REQ_FLUSH_RESUME,
    "REQ-RESET-DURING": REQ_RESET_DURING,
    "REQ-RESET-IDLE": REQ_RESET_IDLE,
    "REQ-RESET-OLD": REQ_RESET_OLD,
    "REQ-RESET-NEW": REQ_RESET_NEW,
}

DIAGNOSTIC_GROUP_DEFS = {
    "DIAG-REQ-ISSUE-ORDER": DIAG_ISSUE_ORDER,
    "DIAG-REQ-RESP-MODES": DIAG_STAGE,
    "DIAG-REQ-RESP-FLAGS": DIAG_FLAGS,
    "DIAG-REQ-ENQ-SUPPRESS": DIAG_SUPPRESS,
    "DIAG-REQ-CROSS-LANE": DIAG_XLANE,
    "DIAG-REQ-SAME-CYCLE": DIAG_SAME_CYCLE,
}


def instantiate_formal_groups(prefix: str = "PTWFilterEntry_3") -> dict:
    """Instantiate every formal group (capture=True) for one coverage run."""
    return {
        name: definition.instantiate(f"{prefix}.{name}")
        for name, definition in FORMAL_GROUP_DEFS.items()
    }


def instantiate_diagnostic_groups(prefix: str = "PTWFilterEntry_3") -> dict:
    """Instantiate auxiliary diagnostic groups (capture=False, goal=0)."""
    return {
        name: definition.instantiate(f"{prefix}.{name}", capture=False)
        for name, definition in DIAGNOSTIC_GROUP_DEFS.items()
    }


# ---------------------------------------------------------------------------
# Sampling entry points.  Call each helper from the monitor/checker path after
# reading the real DUT snapshot for that event; never sample expected-only data.
# ---------------------------------------------------------------------------

def sample_dedup_accept(group, *, lane: int, s2xlate: int) -> None:
    """Sample CK-ALLOC accepted-request lane and mode."""
    group.sample({"lane": lane, "s2xlate": s2xlate})


def sample_dedup_outcome(group, *, outcome: str) -> None:
    """Sample CK-ALLOC dedup result (single_issue/same_key_merged/diff_mode_separate)."""
    group.sample({"dedup_outcome": outcome})


def sample_dedup_attr(group, *, attr: str) -> None:
    """Sample CK-ALLOC retained first-request attribute on a matching response."""
    group.sample({"retained_attr": attr})


def sample_cap_boundary(group, *, lane: int, boundary: str, accepted: int) -> None:
    """Sample CK-CAP empty/last_slot/overflow boundary and actual acceptance."""
    group.sample(
        {"lane": lane, "capacity_boundary": boundary, "accepted": accepted}
    )


def sample_cap_retry(group, *, retry: str, accepted: int) -> None:
    """Sample CK-CAP release same-cycle suppress and next-cycle retry accept."""
    group.sample({"release_retry": retry, "accepted": accepted})


def sample_issue(group, *, outcome: str, ready: int) -> None:
    """Sample CK-ISSUE observed issue/backpressure outcome and ready level."""
    group.sample({"issue_outcome": outcome, "ready": ready})


def sample_resp_s1(group, *, response_class: str, refill: int) -> None:
    """Sample CK-RETURN response class and actual io_refill value."""
    group.sample({"response_class": response_class, "refill": refill})


def sample_resp_s1_retry(group, *, result: str) -> None:
    """Sample CK-RETURN accepted retry after a matching response release."""
    group.sample({"retry_result": result})


def sample_flush_pre(
    group, *, sent_present: int, pending_present: int, pre_edge_candidate: int
) -> None:
    """Sample CK-FLUSH pre-edge entries and candidate visibility."""
    group.sample(
        {
            "sent_present": sent_present,
            "pending_present": pending_present,
            "pre_edge_candidate": pre_edge_candidate,
        }
    )


def sample_flush_post(group, *, old_issue_count: int) -> None:
    """Sample CK-FLUSH post-edge count of old-key issues (expected cleared 0)."""
    group.sample({"old_issue_after_flush": old_issue_count})


def sample_flush_resume(group, *, accepted: int) -> None:
    """Sample CK-FLUSH new-key acceptance after flush release."""
    group.sample({"resume_accept": accepted})


def sample_reset_during(group, *, valid: int) -> None:
    """Sample CK-RESET io_ptw_req_0_valid while reset is held high."""
    group.sample({"during_reset_valid": valid})


def sample_reset_idle(group, *, txn_count: int) -> None:
    """Sample CK-RESET handshake count in the idle cycle after reset release."""
    group.sample({"idle_after_release_txn": txn_count})


def sample_reset_old(group, *, old_issue_count: int) -> None:
    """Sample CK-RESET count of old-key issues after reset (expected cleared 0)."""
    group.sample({"old_issue_after_reset": old_issue_count})


def sample_reset_new(group, *, accepted: int) -> None:
    """Sample CK-RESET new-key acceptance after reset release."""
    group.sample({"new_key_accept": accepted})


def sample_diagnostic(group, record: dict) -> None:
    """Sample an auxiliary diagnostic group with the observed fields."""
    group.sample(dict(record))


# ---------------------------------------------------------------------------
# Runtime sampling from the environment's single comparison path
# ---------------------------------------------------------------------------

LANE_SLOT_RANGES = {
    0: (0, 1, 2, 3, 4),
    1: (5, 6, 7, 8, 9),
    2: (10, 11, 12, 13, 14, 15),
}


def _lane_of_slot(slot: int) -> int:
    for lane, slots in LANE_SLOT_RANGES.items():
        if slot in slots:
            return lane
    raise ValueError(f"slot {slot!r} does not belong to any input lane")


class FunctionalCoverageSampler:
    """Sample formal functional coverage from real DUT comparison cycles.

    Every observation is taken from the pre-edge DUT snapshot together with the
    independent input-history model decision in the same pass that performs the
    output comparison.  Bins are not filled from planned stimulus alone.
    """

    def __init__(self, groups=None):
        self.groups = FORMAL_COVERAGE_GROUPS if groups is None else groups
        self.prev_issued = False
        self.issued_keys = set()
        self.released_keys = set()
        self.retry_candidates = set()
        self.post_flush_old_keys = None
        self.flush_resume_pending = False
        self.flush_old_keys = set()
        self.post_reset_old_keys = None
        self.reset_resume_pending = False
        self.reset_old_keys = set()

    def _group(self, name):
        return self.groups[name]

    def on_reset(self, *, pre_valid, pre_keys, during_reset, idle):
        self.prev_issued = False
        self.issued_keys.clear()
        self.released_keys.clear()
        self.retry_candidates.clear()
        self.post_flush_old_keys = None
        self.flush_resume_pending = False
        self.flush_old_keys = set()
        self.post_reset_old_keys = None
        self.reset_resume_pending = False
        self.reset_old_keys = set()
        if pre_valid > 0:
            sample_reset_during(
                self._group("REQ-RESET-DURING"),
                valid=int(during_reset.ptw_req_valid),
            )
            sample_reset_idle(
                self._group("REQ-RESET-IDLE"),
                txn_count=int(bool(idle.ptw_req_valid)),
            )
            self.post_reset_old_keys = set(pre_keys)
            self.reset_old_keys = set(pre_keys)
            self.reset_resume_pending = True

    def sample_cycle(self, *, model, inputs, expected, actual):
        actual_valid = int(actual.ptw_req_valid)
        issue_fired = bool(actual_valid and inputs.ready)
        issued_key = (
            (int(actual.ptw_req_vpn), int(actual.ptw_req_s2xlate))
            if issue_fired
            else None
        )

        if self.post_flush_old_keys is not None:
            if actual_valid == 0 and not issue_fired:
                sample_flush_post(
                    self._group("REQ-FLUSH-POST"), old_issue_count=0
                )
            self.post_flush_old_keys = None
        if (
            self.flush_resume_pending
            and issue_fired
            and issued_key not in self.flush_old_keys
        ):
            sample_flush_resume(self._group("REQ-FLUSH-RESUME"), accepted=1)
            self.flush_resume_pending = False

        if self.post_reset_old_keys is not None:
            if actual_valid == 0 and not issue_fired:
                sample_reset_old(
                    self._group("REQ-RESET-OLD"), old_issue_count=0
                )
            self.post_reset_old_keys = None
        if (
            self.reset_resume_pending
            and issue_fired
            and issued_key not in self.reset_old_keys
        ):
            sample_reset_new(self._group("REQ-RESET-NEW"), accepted=1)
            self.reset_resume_pending = False

        if inputs.reset:
            self.prev_issued = False
            return

        occ_slots = [i for i in range(16) if model.valid[i]]
        occupied_keys = {
            (model.vpn[i], model.s2xlate[i]) for i in occ_slots
        }
        prev_retry_candidates = set(self.retry_candidates)
        self.retry_candidates = set()

        # CK-ALLOC / REQ-DEDUP
        if issue_fired and expected.issue_slot is not None:
            lane = _lane_of_slot(expected.issue_slot)
            sample_dedup_accept(
                self._group("REQ-DEDUP-ACCEPT"),
                lane=lane,
                s2xlate=int(actual.ptw_req_s2xlate),
            )
            if issued_key not in self.released_keys:
                sample_dedup_outcome(
                    self._group("REQ-DEDUP-OUTCOME"), outcome="single_issue"
                )
            if any(
                key[0] == issued_key[0] and key[1] != issued_key[1]
                for key in self.issued_keys
            ):
                sample_dedup_outcome(
                    self._group("REQ-DEDUP-OUTCOME"),
                    outcome="diff_mode_separate",
                )
        if issue_fired and issued_key is not None:
            self.issued_keys.add(issued_key)

        if inputs.response.valid and actual.refill == 1:
            gpa = int(actual.getGpa)
            hw = int(actual.fromHwPrefetch)
            if gpa and hw:
                attr = "both_1"
            elif gpa:
                attr = "getgpa_1"
            elif hw:
                attr = "fromhw_1"
            else:
                attr = "getgpa_0_fromhw_0"
            sample_dedup_attr(self._group("REQ-DEDUP-ATTR"), attr=attr)

        if not inputs.flush:
            alloc_by_lane = {
                alloc.lane: alloc for alloc in expected.allocations
            }
            same_key_lanes = {}
            for lane, req in enumerate(inputs.tlb_requests()):
                if not req.valid:
                    continue
                key = (req.vpn, req.s2xlate)
                same_key_lanes.setdefault(key, []).append(lane)
                slots = LANE_SLOT_RANGES[lane]
                capacity = len(slots)
                pre_occ = sum(1 for slot in slots if model.valid[slot])
                duplicate = key in occupied_keys
                alloc = alloc_by_lane.get(lane)
                if alloc is not None and alloc.request != req:
                    alloc = None
                response_suppressed = bool(
                    inputs.response.valid
                    and model.input_matches_response(
                        req, inputs.response, inputs.csr
                    )
                )
                if alloc is not None:
                    if pre_occ == 0:
                        sample_cap_boundary(
                            self._group("REQ-CAP-BOUNDARY"),
                            lane=lane,
                            boundary="empty",
                            accepted=1,
                        )
                    if pre_occ == capacity - 1:
                        sample_cap_boundary(
                            self._group("REQ-CAP-BOUNDARY"),
                            lane=lane,
                            boundary="last_slot",
                            accepted=1,
                        )
                    if key in prev_retry_candidates:
                        sample_cap_retry(
                            self._group("REQ-CAP-RETRY"),
                            retry="next_cycle_accept",
                            accepted=1,
                        )
                elif (
                    not duplicate
                    and not response_suppressed
                    and pre_occ >= capacity
                ):
                    sample_cap_boundary(
                        self._group("REQ-CAP-BOUNDARY"),
                        lane=lane,
                        boundary="overflow",
                        accepted=0,
                    )
                    if inputs.response.valid and expected.matched_slots:
                        sample_cap_retry(
                            self._group("REQ-CAP-RETRY"),
                            retry="same_cycle_suppress",
                            accepted=0,
                        )
                        self.retry_candidates.add(key)
            for key, lanes in same_key_lanes.items():
                if len(lanes) >= 2 and sum(
                    1
                    for alloc in expected.allocations
                    if (alloc.request.vpn, alloc.request.s2xlate) == key
                ) == 1:
                    sample_dedup_outcome(
                        self._group("REQ-DEDUP-OUTCOME"),
                        outcome="same_key_merged",
                    )

        # CK-ISSUE / REQ-ISSUE
        if actual_valid == 1 and inputs.ready == 0:
            sample_issue(
                self._group("REQ-ISSUE"),
                outcome="wait_no_txn",
                ready=0,
            )
        if issue_fired:
            pre_unsent = [
                i
                for i in range(16)
                if model.valid[i] and not model.sent[i]
            ]
            if len(pre_unsent) > 1:
                sample_issue(
                    self._group("REQ-ISSUE"),
                    outcome="low_candidate_selected",
                    ready=1,
                )
            if self.prev_issued:
                sample_issue(
                    self._group("REQ-ISSUE"),
                    outcome="continuous_issue",
                    ready=1,
                )
            if issued_key in self.released_keys:
                sample_issue(
                    self._group("REQ-ISSUE"),
                    outcome="reissue_after_resp",
                    ready=1,
                )
                sample_resp_s1_retry(
                    self._group("REQ-RESP-S1-RETRY"),
                    result="accepted_after_release",
                )
        for req in inputs.tlb_requests():
            if not req.valid:
                continue
            key = (req.vpn, req.s2xlate)
            if key not in occupied_keys:
                continue
            slots = [
                i
                for i in occ_slots
                if (model.vpn[i], model.s2xlate[i]) == key
            ]
            if (
                slots
                and all(model.sent[i] for i in slots)
                and issued_key != key
            ):
                sample_issue(
                    self._group("REQ-ISSUE"),
                    outcome="no_reissue_before_resp",
                    ready=int(inputs.ready),
                )
                break

        # CK-RETURN / REQ-RESP-S1
        if inputs.response.valid:
            resp = inputs.response
            matched = list(expected.matched_slots)
            response_class = None
            if matched:
                first = matched[0]
                if not model.sent[first]:
                    response_class = "unsent_hit"
                elif model.s2xlate[first] == 0:
                    if (
                        resp.s1_entry_perm_g
                        and resp.s1_entry_asid != inputs.csr.satp_asid
                    ):
                        response_class = "global_exempt_hit"
                    elif (
                        resp.s1_entry_level == 0 and resp.s1_entry_n == 0
                    ):
                        vpn = model.vpn[first]
                        if resp.s1_valididx == (1 << (vpn & 0x7)):
                            response_class = "valididx_correct_hit"
                        else:
                            response_class = "correct_asid_hit"
                    else:
                        response_class = "correct_asid_hit"
            else:
                mode0_slots = [
                    i for i in occ_slots if model.s2xlate[i] == 0
                ]
                if resp.s2xlate == 0 and mode0_slots:
                    if (
                        resp.s1_entry_asid != inputs.csr.satp_asid
                        and not resp.s1_entry_perm_g
                    ):
                        corrected = replace(
                            resp, s1_entry_asid=inputs.csr.satp_asid
                        )
                        if model.match_response(corrected, inputs.csr):
                            response_class = "wrong_asid_reject"
                    if response_class is None:
                        all_bits = replace(resp, s1_valididx=0xFF)
                        if (
                            all_bits != resp
                            and model.match_response(all_bits, inputs.csr)
                        ):
                            response_class = "valididx_neighbor_reject"
            if response_class is not None:
                sample_resp_s1(
                    self._group("REQ-RESP-S1"),
                    response_class=response_class,
                    refill=int(actual.refill),
                )
            if matched:
                for slot in matched:
                    self.released_keys.add(
                        (model.vpn[slot], model.s2xlate[slot])
                    )

        # CK-FLUSH / REQ-FLUSH
        if inputs.flush:
            sent_present = int(any(model.sent[i] for i in occ_slots))
            pending_present = int(
                any(not model.sent[i] for i in occ_slots)
            )
            sample_flush_pre(
                self._group("REQ-FLUSH-PRE"),
                sent_present=sent_present,
                pending_present=pending_present,
                pre_edge_candidate=actual_valid,
            )
            if occ_slots:
                self.post_flush_old_keys = {
                    (model.vpn[i], model.s2xlate[i]) for i in occ_slots
                }
                self.flush_old_keys = set(self.post_flush_old_keys)
                self.flush_resume_pending = True

        self.prev_issued = issue_fired


FORMAL_COVERAGE_GROUPS = instantiate_formal_groups("PTWFilterEntry_3")
