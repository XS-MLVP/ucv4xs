"""Functional coverage model for LoadQueue (Toffee CoverGroupDef declarations).

Scope
-----
This module implements the functional coverage definitions required by
`docs/spec/verification/LoadQueue.md` and the design checkpoints in
`docs/spec/design/LoadQueue.md`.  Group names and point descriptions are
traceable to the verification specification:

* CK-VLQ-ALLOC        -> S-VLQ-SINGLE / S-VLQ-MULTI8 / S-VLQ-CONTIG / S-VLQ-WRAP120
* CK-RAR              -> S-RAR-RECORD-QUERY-HIT / S-RAR-RELEASE-RECLAIM / S-RAR-MULTIQUERY / S-RAR-WRAP96
* CK-RAW              -> S-RAW-CONFLICT-ROLLBACK / S-RAW-NONCONFLICT / S-RAW-UNREADY / S-RAW-WRAP56
* CK-REPLAY           -> S-REPLAY-ALLOC-EMIT / S-REPLAY-BACKPRESSURE / S-REPLAY-FEEDBACK-RELEASE /
                         S-REPLAY-HINT-WAKEUP / S-REPLAY-WRAP36
* CK-UNCACHE          -> S-UNCACHE-REQ-RESP / S-UNCACHE-ERROR / S-UNCACHE-BYPASS /
                         S-UNCACHE-CAPACITY16 / S-UNCACHE-LATE-ORDER
* CK-TOP-GLUE         -> S-TOP-SHARED-LDIN / S-TOP-CONCURRENT
* CK-CLOCK-RESET      -> S-CR-RESET-IDLE / S-CR-RESET-INFLIGHT

CK-REDIR and CK-PROTOCOL-DOMAIN have only gap/na cells in the current
verification specification (FC-REDIR / FC-PROTOCOL-DOMAIN are open and require
authoritative reset/redirect and interface-domain contracts).  They therefore
have no formal coverage bins here; no hit is fabricated for them.  Their gaps
remain visible in the design/verification specifications.

Sampling contract
-----------------
Every formal group uses exactly one sampling method:

* Signal-bound groups (`SIGNAL_BOUND_GROUPS`): instantiate the group and bind
  it to a real DUT clock edge through `build_top_glue_execution()`; the group
  is then handed to `Execution(backend, coverage=[group])`.
* Transaction-sampled groups (`TRANSACTION_SAMPLED_GROUPS`): a Monitor that
  already captures the immutable transaction snapshot for comparison calls
  `sample_transaction(group, record)` on the same consumption path.  Records
  contain only fields derived from real DUT snapshots and the independent input
  ledger; they never read DUT internal state.

Formal groups are always instantiated with `capture=True` (the default).  The
auxiliary self-check group is instantiated with `capture=False` and is checked
locally through `report()`; it is never merged into formal functional coverage.

Declarations here do not claim that sampling has run.  Actual hits and
comparison evidence are produced only by real `RunToffee` executions in later
stages.

Threshold / goal semantics
--------------------------
All formal points use weight=1 (the default) and goal=100.0; each formal group
also sets goal=100.0.  No `ignore` or `illegal` bins are declared: legal
outcomes are counted by positive bins, while forbidden outputs (ghost
completions, cross-transaction responses, duplicate releases, early releases,
spurious rollback/mdpTrain, etc.) are rejected by the independent comparator /
scoreboard rather than by coverage.  Necessary value combinations are modeled
as explicit multi-bin points (for example enq_batch, concurrent_blocks,
query_batch, alloc_batch, backpressure_cycles) instead of cross products so
that every formal bin is reachable by a compliant DUT under legal stimulus.
The auxiliary self-check group is instantiated with capture=False and checked
only locally through report()/covered; it never contributes to formal coverage.

Transaction sample records must contain every field listed for that group in
TRANSACTION_SAMPLED_GROUPS (missing fields are sampling errors).  For points
gated by iff on an event kind, supply a neutral out-of-bin value (for example
0 or \"not_applicable\") for the other event kinds so no legal bin is counted
spuriously.
"""

from toffee import (
    Bin,
    CoverGroupDef,
    CoverPointDef,
    Execution,
    Iff,
    RisingEdge,
)

__all__ = [
    "VLQ_ALLOC",
    "RAR_QUERY",
    "RAW_QUERY",
    "REPLAY_LIFECYCLE",
    "UNCACHE",
    "TOP_GLUE_SIGNALS",
    "TOP_CONCURRENT",
    "CLOCK_RESET",
    "SELFTEST_AUX",
    "SIGNAL_BOUND_GROUPS",
    "TRANSACTION_SAMPLED_GROUPS",
    "SAMPLING_PLAN",
    "COMPARISON_BINDINGS",
    "make_group",
    "sample_transaction",
    "make_bound_top_glue_group",
    "build_top_glue_execution",
    "make_selftest_group",
    "check_selftest_group",
]


# ---------------------------------------------------------------------------
# Formal groups (capture=True by default, goal=100.0)
# ---------------------------------------------------------------------------

VLQ_ALLOC = CoverGroupDef(
    "vlq_alloc",
    (
        CoverPointDef(
            "enq_batch",
            {
                "single": Bin.values(1),
                "partial_multi": Bin.range(2, 7),
                "full8": Bin.values(8),
            },
            description=(
                "[CK-VLQ-ALLOC] 合法 enq 接受拍的有效路数：单路、部分多路、8 路同拍"
                "（M-VLQ-SINGLE-COMPLETE, M-VLQ-MULTI8-ALL, M-VLQ-MULTI8-SUBSET）"
            ),
        ),
        CoverPointDef(
            "deq_outcome",
            {
                "single_complete": Bin.values("single_complete"),
                "prefix_advance": Bin.values("prefix_advance"),
                "gap_stall": Bin.values("gap_stall"),
                "no_ghost": Bin.values("no_ghost"),
                "wrap_conserved": Bin.values("wrap_conserved"),
            },
            description=(
                "[CK-VLQ-ALLOC] 连续完成前缀、缺口停顿、无幽灵完成与 120 项回绕守恒的实测结果"
                "（M-VLQ-SINGLE-COMPLETE, M-VLQ-SINGLE-NO-GHOST, M-VLQ-CONTIG-STALL, "
                "M-VLQ-CONTIG-ADVANCE, M-VLQ-WRAP-CONSERVE）"
            ),
        ),
        CoverPointDef(
            "lqidx_relation",
            {
                "contiguous": Bin.values("contiguous"),
                "gapped": Bin.values("gapped"),
                "wrap_boundary": Bin.values("wrap_boundary"),
            },
            description=(
                "[CK-VLQ-ALLOC] 已接受 lqIdx 序列与 120 项边界的相对位置"
                "（S-VLQ-MULTI8, S-VLQ-CONTIG, S-VLQ-WRAP120）"
            ),
        ),
    ),
    goal=100.0,
    description="VLQ 8 路 enq、连续完成前缀与 120 项回绕的功能覆盖。",
)

RAR_QUERY = CoverGroupDef(
    "rar_query",
    (
        CoverPointDef(
            "query_response",
            {
                "hit_nuke": Bin.values("hit_nuke"),
                "miss_nonnuke": Bin.values("miss_nonnuke"),
                "released_nohit": Bin.values("released_nohit"),
                "keep_unreleased": Bin.values("keep_unreleased"),
            },
            description=(
                "[CK-RAR] 活动记录命中、无记录不误命中、释放后不命中及未释放记录保持"
                "（M-RAR-HIT-NUKE, M-RAR-MISS-NONUKE, M-RAR-RELEASED-NOHIT, M-RAR-KEEP-UNRELEASED）"
            ),
        ),
        CoverPointDef(
            "query_batch",
            {
                "single": Bin.values(1),
                "multi": Bin.range(2, 3),
            },
            description=(
                "[CK-RAR] 同拍 3 路 rarNukeQuery 的并发路数与逐路隔离"
                "（M-RAR-3WAY-ISOLATION）"
            ),
        ),
        CoverPointDef(
            "query_lane",
            {
                "lane0": Bin.values(0),
                "lane1": Bin.values(1),
                "lane2": Bin.values(2),
            },
            description="[CK-RAR] 3 路查询各自实际发生响应（M-RAR-3WAY-ISOLATION）",
        ),
        CoverPointDef(
            "wrap_state",
            {
                "normal": Bin.values("normal"),
                "wrap_boundary": Bin.values("wrap_boundary"),
            },
            description="[CK-RAR] 96 项槽位回绕边界前后的查询（M-RAR-WRAP-NO-STALE）",
        ),
    ),
    goal=100.0,
    description="RAR 96 项记录、3 路 nuke 查询与 release/回绕覆盖。",
)

RAW_QUERY = CoverGroupDef(
    "raw_query",
    (
        CoverPointDef(
            "query_decision",
            {
                "conflict": Bin.values("conflict"),
                "no_conflict": Bin.values("no_conflict"),
                "unready": Bin.values("unready"),
                "wrap_conflict": Bin.values("wrap_conflict"),
            },
            description=(
                "[CK-RAW] RAW 查询冲突、无冲突、未就绪及 56 项回绕边界的独立判定类别"
                "（M-RAW-CONFLICT-ROLLBACK, M-RAW-NOCONFLICT-NOROLLBACK, "
                "M-RAW-UNREADY-NOFALSE, M-RAW-WRAP-CONSISTENT）"
            ),
        ),
        CoverPointDef(
            "rollback_observed",
            {
                "none": Bin.values(0),
                "rollback": Bin.range(1, 2),
            },
            description=(
                "[CK-RAW] io_nuke_rollback_0..1 实际脉冲路数：无脉冲或 1..2 路"
                "（M-RAW-CONFLICT-ROLLBACK, M-RAW-NOCONFLICT-NOROLLBACK, M-RAW-UNREADY-NOFALSE）"
            ),
        ),
        CoverPointDef(
            "mdptrain_observed",
            {
                "silent": Bin.values(0),
                "asserted": Bin.values(1),
            },
            description=(
                "[CK-RAW] io_mdpTrain_valid 在适用/不适用冲突条件下的实测状态"
                "（M-RAW-CONFLICT-MDPTRAIN, M-RAW-NOCONFLICT-NOROLLBACK）"
            ),
        ),
        CoverPointDef(
            "query_lane",
            {
                "lane0": Bin.values(0),
                "lane1": Bin.values(1),
                "lane2": Bin.values(2),
            },
            description="[CK-RAW] 3 路 rawNukeQuery 各自实际发生查询（S-RAW-CONFLICT-ROLLBACK）",
        ),
    ),
    goal=100.0,
    description="RAW 56 项监视、3 路查询、rollback/mdpTrain 与回绕覆盖。",
)

REPLAY_LIFECYCLE = CoverGroupDef(
    "replay_lifecycle",
    (
        CoverPointDef(
            "event",
            {
                "alloc": Bin.values("alloc"),
                "output": Bin.values("output"),
                "backpressure": Bin.values("backpressure"),
                "feedback_release": Bin.values("feedback_release"),
                "wrap_reuse": Bin.values("wrap_reuse"),
                "hint_effect": Bin.values("hint_effect"),
            },
            description=(
                "[CK-REPLAY] Replay 分配、输出握手、背压保持、反馈释放、36 项回绕复用与 hint/wakeup 效应"
                "（M-REPLAY-ALLOC-INDEX, M-REPLAY-OUTPUT-IDENTITY, M-REPLAY-BACKPRESSURE-HOLD, "
                "M-REPLAY-RELEASE-ONCE, M-REPLAY-NO-EARLY-RELEASE, M-REPLAY-HINT-EFFECT, "
                "M-REPLAY-WRAP-CONSERVE）"
            ),
        ),
        CoverPointDef(
            "output_lane",
            {
                "lane0": Bin.values(0),
                "lane1": Bin.values(1),
                "lane2": Bin.values(2),
            },
            description="[CK-REPLAY] 3 路 io_replay 各自发生有效握手（M-REPLAY-OUTPUT-IDENTITY）",
        ),
        CoverPointDef(
            "alloc_batch",
            {
                "single": Bin.values(1),
                "multi": Bin.range(2, 3),
            },
            iff=Iff.equals("event", "alloc"),
            description="[CK-REPLAY] io_lrqAlloc_0..2 同拍有效分配路数（M-REPLAY-ALLOC-INDEX）",
        ),
        CoverPointDef(
            "backpressure_cycles",
            {
                "single": Bin.values(1),
                "multi": Bin.range(2, 64),
            },
            iff=Iff.equals("event", "backpressure"),
            description="[CK-REPLAY] ready=0 背压保持拍数：单拍与多拍（M-REPLAY-BACKPRESSURE-HOLD）",
        ),
        CoverPointDef(
            "replay_allocate",
            {
                "inactive": Bin.values(0),
                "active": Bin.values(1),
            },
            description="[CK-REPLAY] io_replayAllocate 在适用/不适用条件的状态（M-REPLAY-ALLOCATE-SPECIAL）",
        ),
        CoverPointDef(
            "special_mode",
            {
                "inactive": Bin.values(0),
                "active": Bin.values(1),
            },
            description="[CK-REPLAY] io_specialMode 在适用/不适用条件的状态（M-REPLAY-ALLOCATE-SPECIAL）",
        ),
        CoverPointDef(
            "hint_effect",
            {
                "selected": Bin.values("selected"),
                "unchanged": Bin.values("unchanged"),
            },
            iff=Iff.equals("event", "hint_effect"),
            description=(
                "[CK-REPLAY] 相关 hint/wakeup 选择效应与无关提示无副作用"
                "（M-REPLAY-HINT-EFFECT）"
            ),
        ),
        CoverPointDef(
            "release_guard",
            {
                "released_once": Bin.values("released_once"),
                "no_early_release": Bin.values("no_early_release"),
            },
            iff=Iff.equals("event", "feedback_release"),
            description=(
                "[CK-REPLAY] 合法反馈后恰好释放一次，且未反馈前不提前释放"
                "（M-REPLAY-RELEASE-ONCE, M-REPLAY-NO-EARLY-RELEASE）"
            ),
        ),
    ),
    goal=100.0,
    description="Replay 36 项（3 bank×12）分配/选择/反馈/背压/hint 生命周期覆盖。",
)

UNCACHE = CoverGroupDef(
    "uncache",
    (
        CoverPointDef(
            "event",
            {
                "req_handshake": Bin.values("req_handshake"),
                "resp_match": Bin.values("resp_match"),
                "error_hold": Bin.values("error_hold"),
                "exception": Bin.values("exception"),
                "nack_rollback": Bin.values("nack_rollback"),
                "bypass_s1": Bin.values("bypass_s1"),
                "bypass_s2": Bin.values("bypass_s2"),
                "mmio_busy": Bin.values("mmio_busy"),
                "capacity_reuse": Bin.values("capacity_reuse"),
                "ooo_response": Bin.values("ooo_response"),
            },
            description=(
                "[CK-UNCACHE] 请求握手、响应匹配、错误保持、异常/回滚、bypass 两级响应、"
                "mmioBusy、16 项容量复用与乱序响应（M-UNCACHE-REQ-FIELDS, M-UNCACHE-RESP-MATCH, "
                "M-UNCACHE-ERROR-HOLD, M-UNCACHE-EXCEPTION, M-UNCACHE-NACK-ROLLBACK, "
                "M-UNCACHE-BYPASS-MATCH, M-UNCACHE-BYPASS-ISOLATION, M-UNCACHE-MMIOBUSY, "
                "M-UNCACHE-CAP16-CONSERVE, M-UNCACHE-OOO-RESP）"
            ),
        ),
        CoverPointDef(
            "bypass_lane",
            {
                "lane0": Bin.values(0),
                "lane1": Bin.values(1),
                "lane2": Bin.values(2),
            },
            description="[CK-UNCACHE] 3 路 io_bypass 各自实际被请求（M-UNCACHE-BYPASS-ISOLATION）",
        ),
        CoverPointDef(
            "bypass_match",
            {
                "match": Bin.values("match"),
                "mismatch": Bin.values("mismatch"),
            },
            description=(
                "[CK-UNCACHE] bypass 匹配请求返回对应项、不匹配请求不串单"
                "（M-UNCACHE-BYPASS-MATCH, M-UNCACHE-BYPASS-ISOLATION）"
            ),
        ),
        CoverPointDef(
            "resp_error_bits",
            {
                "clean": Bin.values(0),
                "error": Bin.values(1),
                "nderr": Bin.values(2),
            },
            description=(
                "[CK-UNCACHE] 响应错误结果域：干净完成、error=1、nderr=1"
                "（M-UNCACHE-ERROR-HOLD）"
            ),
        ),
        CoverPointDef(
            "capacity_level",
            {
                "near_capacity": Bin.values(15),
                "at_capacity": Bin.values(16),
            },
            description="[CK-UNCACHE] 16 项缓冲接近/达到容量边界（M-UNCACHE-CAP16-CONSERVE）",
        ),
    ),
    goal=100.0,
    description="Uncache 16 项请求/响应/bypass/错误/容量覆盖。",
)

# Direct signal-bound group: sampled on every rising clock edge by Execution.
TOP_GLUE_SIGNALS = CoverGroupDef(
    "top_glue_signals",
    (
        CoverPointDef(
            "ldin0_valid",
            {"idle": Bin.values(0), "active": Bin.values(1)},
            description="[CK-TOP-GLUE] io_ldu_ldin_0_valid 在共享 ldin 分发中的有效拍（M-TOP-LDIN-DIST）",
        ),
        CoverPointDef(
            "ldin1_valid",
            {"idle": Bin.values(0), "active": Bin.values(1)},
            description="[CK-TOP-GLUE] io_ldu_ldin_1_valid 在共享 ldin 分发中的有效拍（M-TOP-LDIN-DIST）",
        ),
        CoverPointDef(
            "ldin2_valid",
            {"idle": Bin.values(0), "active": Bin.values(1)},
            description="[CK-TOP-GLUE] io_ldu_ldin_2_valid 在共享 ldin 分发中的有效拍（M-TOP-LDIN-DIST）",
        ),
        CoverPointDef(
            "ldin0_cause0",
            {"not_uncache": Bin.values(0), "uncache": Bin.values(1)},
            iff=Iff.equals("ldin0_valid", 1),
            description=(
                "[CK-TOP-GLUE] 有效 ldin_0 的 rep_info_cause_0：仅 valid&cause_0 进入 Uncache"
                "（M-TOP-LDIN-FILTER）"
            ),
        ),
        CoverPointDef(
            "ldin1_cause0",
            {"not_uncache": Bin.values(0), "uncache": Bin.values(1)},
            iff=Iff.equals("ldin1_valid", 1),
            description=(
                "[CK-TOP-GLUE] 有效 ldin_1 的 rep_info_cause_0：仅 valid&cause_0 进入 Uncache"
                "（M-TOP-LDIN-FILTER）"
            ),
        ),
        CoverPointDef(
            "ldin2_cause0",
            {"not_uncache": Bin.values(0), "uncache": Bin.values(1)},
            iff=Iff.equals("ldin2_valid", 1),
            description=(
                "[CK-TOP-GLUE] 有效 ldin_2 的 rep_info_cause_0：仅 valid&cause_0 进入 Uncache"
                "（M-TOP-LDIN-FILTER）"
            ),
        ),
        CoverPointDef(
            "uncache_req_valid",
            {"idle": Bin.values(0), "active": Bin.values(1)},
            description="[CK-TOP-GLUE] io_uncache_req_valid 顶层共享分发输出（M-TOP-LDIN-DIST）",
        ),
        CoverPointDef(
            "uncache_req_ready",
            {"stall": Bin.values(0), "accept": Bin.values(1)},
            iff=Iff.equals("uncache_req_valid", 1),
            description="[CK-TOP-GLUE] 有效 io_uncache_req 的 ready 反压与接受（M-TOP-LDIN-DIST）",
        ),
    ),
    goal=100.0,
    description="顶层共享 ldin 分发与 Uncache 过滤的直接信号覆盖（RisingEdge(clock) 绑定）。",
)

# Transaction-sampled group for concurrent multi-subblock activity.
TOP_CONCURRENT = CoverGroupDef(
    "top_concurrent",
    (
        CoverPointDef(
            "concurrent_blocks",
            {
                "two": Bin.values(2),
                "three_plus": Bin.range(3, 5),
            },
            description=(
                "[CK-TOP-GLUE] 同一观察窗口内五个子块并发活动的数量（M-TOP-CONCURRENT-NO-DUP）"
            ),
        ),
    ),
    goal=100.0,
    description="顶层五子块并发活动窗口覆盖（Monitor 事务采样）。",
)

CLOCK_RESET = CoverGroupDef(
    "clock_reset",
    (
        CoverPointDef(
            "reset_scenario",
            {
                "idle_new": Bin.values("idle_new"),
                "inflight_new": Bin.values("inflight_new"),
            },
            description=(
                "[CK-CLOCK-RESET] 空闲复位后新事务与在途复位后新事务"
                "（M-CR-RESET-IDLE-NEW, M-CR-RESET-INFLIGHT-NEW）"
            ),
        ),
    ),
    goal=100.0,
    description="时钟/复位后新身份事务可观察覆盖（Monitor 事务采样）。",
)


# ---------------------------------------------------------------------------
# Auxiliary self-check group: capture=False, local report() assertions only
# ---------------------------------------------------------------------------

SELFTEST_AUX = CoverGroupDef(
    "coverage_selfcheck",
    (
        CoverPointDef(
            "path",
            {
                "monitor_sample": Bin.values("monitor_sample"),
                "signal_bind": Bin.values("signal_bind"),
            },
            description="辅助自检：记录事务采样与信号绑定两条路径的局部样本。",
        ),
        CoverPointDef(
            "result",
            {
                "ok": Bin.values("ok"),
            },
            description="辅助自检：局部采样记录成功。",
        ),
    ),
    description="Auxiliary capture=False self-check group; excluded from formal functional coverage.",
)


# ---------------------------------------------------------------------------
# Sampling declarations and entry points
# ---------------------------------------------------------------------------

SIGNAL_BOUND_GROUPS = {
    "top_glue_signals": {
        "definition": TOP_GLUE_SIGNALS,
        "instance": "loadqueue.top_glue_signals",
        "clock_edge": "RisingEdge(dut.clock)",
        "fields": {
            "ldin0_valid": "io_ldu_ldin_0_valid",
            "ldin0_cause0": "io_ldu_ldin_0_bits_rep_info_cause_0",
            "ldin1_valid": "io_ldu_ldin_1_valid",
            "ldin1_cause0": "io_ldu_ldin_1_bits_rep_info_cause_0",
            "ldin2_valid": "io_ldu_ldin_2_valid",
            "ldin2_cause0": "io_ldu_ldin_2_bits_rep_info_cause_0",
            "uncache_req_valid": "io_uncache_req_valid",
            "uncache_req_ready": "io_uncache_req_ready",
        },
        "sampling_entry": "build_top_glue_execution",
        "checkpoint": "CK-TOP-GLUE",
        "mode": "signal_bind",
    },
}

TRANSACTION_SAMPLED_GROUPS = {
    "vlq_alloc": {
        "definition": VLQ_ALLOC,
        "instance": "loadqueue.vlq_alloc",
        "checkpoint": "CK-VLQ-ALLOC",
        "scenarios": ["S-VLQ-SINGLE", "S-VLQ-MULTI8", "S-VLQ-CONTIG", "S-VLQ-WRAP120"],
        "fields": ["enq_batch", "deq_outcome", "lqidx_relation"],
        "sampling_entry": "sample_transaction",
        "source": "Monitor 捕获的真实 enq/deq 快照 + 独立输入账本",
        "mode": "monitor_sample",
    },
    "rar_query": {
        "definition": RAR_QUERY,
        "instance": "loadqueue.rar_query",
        "checkpoint": "CK-RAR",
        "scenarios": [
            "S-RAR-RECORD-QUERY-HIT",
            "S-RAR-RELEASE-RECLAIM",
            "S-RAR-MULTIQUERY",
            "S-RAR-WRAP96",
        ],
        "fields": ["query_response", "query_batch", "query_lane", "wrap_state"],
        "sampling_entry": "sample_transaction",
        "source": "Monitor 捕获的 rarNukeQuery 请求/响应快照 + 独立记录/释放模型",
        "mode": "monitor_sample",
    },
    "raw_query": {
        "definition": RAW_QUERY,
        "instance": "loadqueue.raw_query",
        "checkpoint": "CK-RAW",
        "scenarios": [
            "S-RAW-CONFLICT-ROLLBACK",
            "S-RAW-NONCONFLICT",
            "S-RAW-UNREADY",
            "S-RAW-WRAP56",
        ],
        "fields": ["query_decision", "rollback_observed", "mdptrain_observed", "query_lane"],
        "sampling_entry": "sample_transaction",
        "source": "Monitor 捕获的 rawNukeQuery/rollback/mdpTrain 快照 + 独立地址/字节/就绪模型",
        "mode": "monitor_sample",
    },
    "replay_lifecycle": {
        "definition": REPLAY_LIFECYCLE,
        "instance": "loadqueue.replay_lifecycle",
        "checkpoint": "CK-REPLAY",
        "scenarios": [
            "S-REPLAY-ALLOC-EMIT",
            "S-REPLAY-BACKPRESSURE",
            "S-REPLAY-FEEDBACK-RELEASE",
            "S-REPLAY-HINT-WAKEUP",
            "S-REPLAY-WRAP36",
        ],
        "fields": [
            "event",
            "output_lane",
            "alloc_batch",
            "backpressure_cycles",
            "replay_allocate",
            "special_mode",
            "hint_effect",
            "release_guard",
        ],
        "sampling_entry": "sample_transaction",
        "source": "Monitor 捕获的 lrqAlloc/replay/credit 快照 + 独立生命周期账本",
        "mode": "monitor_sample",
    },
    "uncache": {
        "definition": UNCACHE,
        "instance": "loadqueue.uncache",
        "checkpoint": "CK-UNCACHE",
        "scenarios": [
            "S-UNCACHE-REQ-RESP",
            "S-UNCACHE-ERROR",
            "S-UNCACHE-BYPASS",
            "S-UNCACHE-CAPACITY16",
            "S-UNCACHE-LATE-ORDER",
        ],
        "fields": [
            "event",
            "bypass_lane",
            "bypass_match",
            "resp_error_bits",
            "capacity_level",
        ],
        "sampling_entry": "sample_transaction",
        "source": "Monitor 捕获的 uncache 请求/响应/bypass/exception 快照 + 独立事务账本",
        "mode": "monitor_sample",
    },
    "top_concurrent": {
        "definition": TOP_CONCURRENT,
        "instance": "loadqueue.top_concurrent",
        "checkpoint": "CK-TOP-GLUE",
        "scenarios": ["S-TOP-CONCURRENT"],
        "fields": ["concurrent_blocks"],
        "sampling_entry": "sample_transaction",
        "source": "Monitor 同拍五子块活动快照（仅公开端口事务）",
        "mode": "monitor_sample",
    },
    "clock_reset": {
        "definition": CLOCK_RESET,
        "instance": "loadqueue.clock_reset",
        "checkpoint": "CK-CLOCK-RESET",
        "scenarios": ["S-CR-RESET-IDLE", "S-CR-RESET-INFLIGHT"],
        "fields": ["reset_scenario"],
        "sampling_entry": "sample_transaction",
        "source": "Monitor 复位前后公开事务快照 + 独立新事务账本",
        "mode": "monitor_sample",
    },
}

SAMPLING_PLAN = {
    "formal_groups": list(TRANSACTION_SAMPLED_GROUPS) + list(SIGNAL_BOUND_GROUPS),
    "signal_bound": SIGNAL_BOUND_GROUPS,
    "transaction_sampled": TRANSACTION_SAMPLED_GROUPS,
    "auxiliary_selfcheck": {
        "definition": SELFTEST_AUX,
        "instance": "loadqueue.coverage_selfcheck",
        "capture": False,
        "entry": "make_selftest_group / check_selftest_group",
    },
    "unsampled_checkpoints": {
        "CK-REDIR": "FC-REDIR open; only gap cells, no formal bins",
        "CK-PROTOCOL-DOMAIN": "FC-PROTOCOL-DOMAIN open; only gap/na cells, no formal bins",
    },
}


# Sampling conditions and comparison locations for traceability.  These are
# declarations of where later env/tests must sample and compare; they do not
# claim that any execution has happened.
COMPARISON_BINDINGS = {
    "vlq_alloc": {
        "sampling_condition": "每个真实 enq 接受拍及随后的 lqDeq/lqDeqPtr 观察窗口；记录来自输入账本与公开输出快照",
        "comparison": "env Monitor/Scoreboard 按 M-VLQ-* 矩阵单元调用 ut_check，检查完成前缀/无幽灵/回绕守恒",
    },
    "rar_query": {
        "sampling_condition": "rarNukeQuery req_valid&&req_ready 接受拍及 resp_valid 响应拍；记录由独立记录/释放模型产生",
        "comparison": "Monitor 同一响应快照调用 ut_check(M-RAR-*) 比较 nuke 结论与逐路身份",
    },
    "raw_query": {
        "sampling_condition": "rawNukeQuery 握手拍及 io_nuke_rollback/io_mdpTrain 有效拍；记录来自独立地址/字节/就绪模型",
        "comparison": "Monitor 同一输出快照调用 ut_check(M-RAW-*) 比较冲突判定、rollback/mdpTrain 身份与无误报",
    },
    "replay_lifecycle": {
        "sampling_condition": "lrqAlloc 接受拍、io_replay valid/ready 拍、背压保持拍、反馈释放拍与 hint/wakeup 效应窗口",
        "comparison": "Monitor 同一快照调用 ut_check(M-REPLAY-*) 比较分配索引、payload 身份、背压保持与释放一次",
    },
    "uncache": {
        "sampling_condition": "uncache req 握手拍、idResp/resp 接收拍、bypass s1/s2 有效拍、error/exception/rollback 有效拍与容量边界拍",
        "comparison": "Monitor 同一快照调用 ut_check(M-UNCACHE-*) 比较请求字段、响应归属、错误保持、bypass 隔离与容量守恒",
    },
    "top_glue_signals": {
        "sampling_condition": "Execution 在每个 RisingEdge(dut.clock) 采集 ldin0..2 valid/cause_0 与 uncache_req valid/ready 直接信号",
        "comparison": "真实用例在同一拍/窗口用独立顶层分发预期与 ut_check(M-TOP-LDIN-*) 比较 Uncache 过滤与分发效果",
    },
    "top_concurrent": {
        "sampling_condition": "并发窗口内 Monitor 按同拍公开端口快照统计活跃子块数量",
        "comparison": "用例按合并独立账本调用 ut_check(M-TOP-CONCURRENT-NO-DUP) 比较无重复/丢失/跨块串单",
    },
    "clock_reset": {
        "sampling_condition": "复位释放后 Monitor 捕获新身份事务响应与旧身份窗口快照",
        "comparison": "用例按独立新事务账本调用 ut_check(M-CR-RESET-IDLE-NEW/M-CR-RESET-INFLIGHT-NEW) 比较",
    },
}


def make_group(name: str, instance: str | None = None):
    """Instantiate a formal group declared in this module (capture=True)."""
    spec = TRANSACTION_SAMPLED_GROUPS.get(name) or SIGNAL_BOUND_GROUPS.get(name)
    if spec is None:
        raise KeyError(f"unknown coverage group: {name}")
    return spec["definition"].instantiate(instance or spec["instance"])


def sample_transaction(group, record: dict):
    """Sample one immutable transaction record from the Monitor consumer path."""
    return group.sample(record)


def make_bound_top_glue_group(dut, instance: str | None = None, *, clock=None):
    """Instantiate and bind the signal-level top-glue coverage group."""
    spec = SIGNAL_BOUND_GROUPS["top_glue_signals"]
    if instance is None:
        instance = spec["instance"]
    group = spec["definition"].instantiate(instance)
    fields = {key: getattr(dut, attr) for key, attr in spec["fields"].items()}
    group.bind(
        trigger=RisingEdge(clock if clock is not None else dut.clock),
        fields=fields,
        strategy="auto",
    )
    return group


def build_top_glue_execution(backend, dut, instance: str = "loadqueue.top_glue_signals"):
    """Instantiate and bind the signal-level top-glue coverage group to a clock edge.

    The returned Execution owns the group; callers must enter it with the same
    backend that owns the DUT clock.  The group is bound exactly once to this
    Execution and must not also be sampled manually.
    """
    group = make_bound_top_glue_group(dut, instance, clock=backend.clock)
    return Execution(backend, coverage=[group])


def make_selftest_group(instance: str = "loadqueue.coverage_selfcheck"):
    """Instantiate the auxiliary self-check group with capture=False."""
    return SELFTEST_AUX.instantiate(instance, capture=False)


def check_selftest_group(group) -> dict:
    """Run a local sample/report assertion on the auxiliary capture=False group."""
    group.sample({"path": "monitor_sample", "result": "ok"})
    group.sample({"path": "signal_bind", "result": "ok"})
    report = group.report()
    if not group.covered:
        raise AssertionError(f"coverage self-check group is not locally covered: {report}")
    return report
