"""Functional coverage model for the InstrUncacheBuffer Toffee UT project.

This module is the single coverage-model owner for DUT InstrUncacheBuffer. It
follows the design spec (ut_project/docs/spec/design/InstrUncacheBuffer.md) and
verification spec (ut_project/docs/spec/verification/InstrUncacheBuffer.md).

Behavior families and active scenarios modelled here:

* G-A-BUFFER: S-A-ORDER, S-A-FIELDS-EXPORTED, S-A-BACKPRESSURE, S-A-STABLE,
  S-A-EDGE-EMPTY-FULL, S-A-EDGE-SIMUL, S-A-EDGE-WRAP
  (R-A-ORDER, R-A-FIELDS, R-A-BACKPRESSURE, R-A-STABLE, R-A-EDGE;
  C-A-ORDER, C-A-FIELDS, C-A-BACKPRESSURE, C-A-STABLE, C-A-EDGE)
* G-D-BUFFER: S-D-ORDER, S-D-FIELDS-EXPORTED, S-D-READY, S-D-EDGE
  (R-D-ORDER, R-D-FIELDS, R-D-READY, R-D-EDGE;
  C-D-ORDER, C-D-FIELDS, C-D-READY, C-D-EDGE)
* G-RESET: S-RESET-STATE (R-RESET-STATE, C-RESET-STATE)
* G-CHANNEL-INDEP: S-CHANNEL-INDEP (R-CHANNEL-INDEP, C-CHANNEL-INDEP)

Non-active scenarios are not turned into formal bins that could pretend to be
covered. They stay explicitly disposed in DEFERRED_SCENARIOS with the spec
status, reason and owner:

* S-A-FIELDS-INTERNAL / S-D-FIELDS-INTERNAL (gap): internal fields are not
  exported by the generated top-level ports.
* S-A-CONST-INPUT-OOD / S-D-FULL-BACKPRESSURE-OOD (out-of-domain): constants
  have no input ports; D structural-full backpressure is unreachable because
  the second D queue has deq_ready hardwired to 1.
* S-RESET-CANCEL / S-LIVENESS (gap, open): reset-cancel semantics and
  fairness/latency bound still lack an independent contract.
* O-B-RESET-PAYLOAD (unproven): RAM is not reset; payload on invalid cycles is
  not guaranteed and is never compared or sampled as a bin.

Sampling contract (one sampling mode per group, see guide_doc/ut_coverage.md):

1. Signal-direct groups A_SIGNAL and D_SIGNAL are instantiated by
   bind_signal_groups() with bind(trigger=RisingEdge(clock), fields=...) and
   handed to Execution(backend, coverage=[...]).
2. Event/transaction groups (A_CYCLE, A_DELIVERY, D_CYCLE, D_DELIVERY,
   RESET_STATE, RESET_RECOVERY, CHANNEL_INDEP) are sampled by the single
   monitor/checker consumption path after the independent comparison, using
   the payload builders below and sample_snapshot(). Values are actual
   observed handshake snapshots and independent scoreboard state, never
   fabricated defaults.
3. COVERAGE_SELFCHECK is an auxiliary self-check group with capture=False used
   only for local assertions in tests/test_coverage_model.py; it is not DUT
   functional coverage credit.

Code and bin hits are observation coverage only: a bin hit is not a proof of
correctness, and nothing in this module claims a simulation has passed.
"""

from toffee import Bin, CoverGroupDef, CoverPointDef, Execution, RisingEdge

DUT_NAME = "InstrUncacheBuffer"
INSTANCE_PREFIX = "instr_uncache_buffer"

# ---------------------------------------------------------------------------
# Traceability metadata (kept next to the coverage model for consistency
# checks in tests/test_coverage_model.py).
# ---------------------------------------------------------------------------

ACTIVE_SCENARIOS = (
    "S-A-ORDER",
    "S-A-FIELDS-EXPORTED",
    "S-A-BACKPRESSURE",
    "S-A-STABLE",
    "S-A-EDGE-EMPTY-FULL",
    "S-A-EDGE-SIMUL",
    "S-A-EDGE-WRAP",
    "S-D-ORDER",
    "S-D-FIELDS-EXPORTED",
    "S-D-READY",
    "S-D-EDGE",
    "S-RESET-STATE",
    "S-CHANNEL-INDEP",
)

CHECKPOINT_IDS = (
    "C-A-ORDER",
    "C-A-FIELDS",
    "C-A-BACKPRESSURE",
    "C-A-STABLE",
    "C-A-EDGE",
    "C-D-ORDER",
    "C-D-FIELDS",
    "C-D-READY",
    "C-D-EDGE",
    "C-RESET-STATE",
    "C-RESET-CANCEL",
    "C-CHANNEL-INDEP",
    "C-LIVENESS",
)

REQUIREMENT_IDS = (
    "R-A-ORDER",
    "R-A-FIELDS",
    "R-A-BACKPRESSURE",
    "R-A-STABLE",
    "R-A-EDGE",
    "R-D-ORDER",
    "R-D-FIELDS",
    "R-D-READY",
    "R-D-EDGE",
    "R-RESET-STATE",
    "R-RESET-CANCEL",
    "R-CHANNEL-INDEP",
    "R-LIVENESS",
)

DEFERRED_SCENARIOS = {
    "S-A-FIELDS-INTERNAL": {
        "status": "gap",
        "checkpoint": "C-A-FIELDS",
        "requirement": "R-A-FIELDS",
        "reason": "顶层 A 输出未导出 opcode/size/source/mask/data（/* unused */），无合法观察路径，不能动态确认内部字段透传。",
        "owner": "顶层端口生成/父级",
    },
    "S-A-CONST-INPUT-OOD": {
        "status": "out-of-domain",
        "checkpoint": "C-A-FIELDS",
        "requirement": "R-A-FIELDS",
        "reason": "顶层 auto_in_a 无 opcode/param/size/source/mask/data/corrupt 输入端口，生成时由常量覆盖，不虚构输入驱动义务。",
        "owner": "上游/父级",
    },
    "S-D-FIELDS-INTERNAL": {
        "status": "gap",
        "checkpoint": "C-D-FIELDS",
        "requirement": "R-D-FIELDS",
        "reason": "顶层 D 输出未导出 opcode/param/size/sink（/* unused */），无合法观察路径，不能动态确认内部字段透传。",
        "owner": "顶层端口生成/上游",
    },
    "S-D-FULL-BACKPRESSURE-OOD": {
        "status": "out-of-domain",
        "checkpoint": "C-D-READY",
        "requirement": "R-D-READY",
        "reason": "第二级 D 队列 deq_ready 硬连 1，输出恒消费，每级至多驻留 1 项，结构 4 项满状态在单时钟可达域内不可达。",
        "owner": "顶层生成/设计 owner",
    },
    "S-RESET-CANCEL": {
        "status": "gap",
        "checkpoint": "C-RESET-CANCEL",
        "requirement": "R-RESET-CANCEL",
        "reason": "R-RESET-CANCEL 为 open，缺少独立复位取消合同与生效沿约定，确认前仅保留观察、不判 PASS。",
        "owner": "设计 owner",
    },
    "S-LIVENESS": {
        "status": "gap",
        "checkpoint": "C-LIVENESS",
        "requirement": "R-LIVENESS",
        "reason": "R-LIVENESS 为 open，缺少延迟上界与公平性合同；有限窗口计数对账不能替代完成性证明。",
        "owner": "设计 owner",
    },
}

# ---------------------------------------------------------------------------
# Signal-direct coverage groups (bind + Execution(coverage=[...])).
# Point names equal the sampled pin names so bind(fields=...) maps directly.
# ---------------------------------------------------------------------------

A_SIGNAL_FIELDS = (
    "auto_in_a_ready",
    "auto_out_a_valid",
    "auto_out_a_bits_param",
    "auto_out_a_bits_corrupt",
)

D_SIGNAL_FIELDS = (
    "auto_out_d_ready",
    "auto_in_d_valid",
)

A_SIGNAL = CoverGroupDef(
    "a_signal",
    (
        CoverPointDef(
            "auto_in_a_ready",
            {"ready": Bin.values(1), "backpressure": Bin.values(0)},
            description="C-A-BACKPRESSURE C-A-EDGE S-A-BACKPRESSURE S-A-EDGE-EMPTY-FULL R-A-BACKPRESSURE R-A-EDGE",
        ),
        CoverPointDef(
            "auto_out_a_valid",
            {"idle": Bin.values(0), "valid": Bin.values(1)},
            description="C-A-ORDER C-A-STABLE S-A-ORDER S-A-STABLE R-A-ORDER R-A-STABLE",
        ),
        CoverPointDef(
            "auto_out_a_bits_param",
            {"zero": Bin.values(0)},
            description="C-A-FIELDS S-A-FIELDS-EXPORTED R-A-FIELDS",
        ),
        CoverPointDef(
            "auto_out_a_bits_corrupt",
            {"zero": Bin.values(0)},
            description="C-A-FIELDS S-A-FIELDS-EXPORTED R-A-FIELDS",
        ),
    ),
    description=(
        "G-A-BUFFER 信号直接采样组（RisingEdge(clock)）：C-A-ORDER C-A-FIELDS "
        "C-A-BACKPRESSURE C-A-STABLE C-A-EDGE S-A-ORDER S-A-FIELDS-EXPORTED "
        "S-A-BACKPRESSURE S-A-STABLE S-A-EDGE-EMPTY-FULL S-A-EDGE-SIMUL "
        "S-A-EDGE-WRAP R-A-ORDER R-A-FIELDS R-A-BACKPRESSURE R-A-STABLE R-A-EDGE"
    ),
)

D_SIGNAL = CoverGroupDef(
    "d_signal",
    (
        CoverPointDef(
            "auto_out_d_ready",
            {"ready": Bin.values(1)},
            description="C-D-READY S-D-READY R-D-READY",
        ),
        CoverPointDef(
            "auto_in_d_valid",
            {"idle": Bin.values(0), "valid": Bin.values(1)},
            description="C-D-ORDER C-D-EDGE S-D-ORDER S-D-EDGE R-D-ORDER R-D-EDGE",
        ),
    ),
    description=(
        "G-D-BUFFER 信号直接采样组（RisingEdge(clock)）：auto_out_d_ready 仅在 "
        "可达周期观察 ready=1；结构满背压 S-D-FULL-BACKPRESSURE-OOD 不设为可达 bin。"
        " C-D-ORDER C-D-READY C-D-EDGE S-D-ORDER S-D-READY S-D-EDGE "
        "R-D-ORDER R-D-READY R-D-EDGE"
    ),
)

# ---------------------------------------------------------------------------
# Monitor/checker-sampled groups (one sample per observed cycle / delivery /
# reset event after independent comparison).
# ---------------------------------------------------------------------------

A_CYCLE = CoverGroupDef(
    "a_cycle",
    (
        CoverPointDef(
            "a_handshake",
            {
                "idle": Bin.values(0),
                "accept_only": Bin.values(1),
                "deliver_only": Bin.values(2),
                "both": Bin.values(3),
            },
            description="C-A-ORDER C-A-EDGE S-A-ORDER S-A-EDGE-SIMUL R-A-ORDER R-A-EDGE",
        ),
        CoverPointDef(
            "a_inflight",
            {
                "zero": Bin.values(0),
                "one": Bin.values(1),
                "two": Bin.values(2),
                "three": Bin.values(3),
                "four": Bin.values(4),
            },
            description="C-A-BACKPRESSURE C-A-EDGE S-A-BACKPRESSURE S-A-EDGE-EMPTY-FULL R-A-BACKPRESSURE R-A-EDGE",
        ),
        CoverPointDef(
            "a_boundary",
            {
                "empty": Bin.values(0),
                "partial": Bin.values(1),
                "full_backpressure": Bin.values(2),
            },
            description="C-A-BACKPRESSURE C-A-EDGE S-A-BACKPRESSURE S-A-EDGE-EMPTY-FULL R-A-BACKPRESSURE R-A-EDGE",
        ),
    ),
    description=(
        "G-A-BUFFER 周期级覆盖（Monitor 每拍真实握手快照，独立比较后 sample）："
        "a_handshake 编码 bit0=接受、bit1=交付；a_inflight 为独立 scoreboard 在途数"
        "（容量推断 4）；a_boundary 由 ready 与在途数归类空/部分/满背压。"
        " C-A-ORDER C-A-BACKPRESSURE C-A-EDGE S-A-ORDER S-A-BACKPRESSURE "
        "S-A-EDGE-EMPTY-FULL S-A-EDGE-SIMUL R-A-ORDER R-A-BACKPRESSURE R-A-EDGE"
    ),
)

A_DELIVERY = CoverGroupDef(
    "a_delivery",
    (
        CoverPointDef(
            "a_user",
            {
                "nc0_mm0": Bin.values(0),
                "nc0_mm1": Bin.values(1),
                "nc1_mm0": Bin.values(2),
                "nc1_mm1": Bin.values(3),
            },
            description="C-A-FIELDS S-A-FIELDS-EXPORTED R-A-FIELDS",
        ),
        CoverPointDef(
            "a_address_class",
            {
                "zero": Bin.values(0),
                "low_32": Bin.range(1, 0xFFFF_FFFF),
                "high_48": Bin.range(0x1_0000_0000, 0xFFFF_FFFF_FFFF),
            },
            description="C-A-FIELDS S-A-FIELDS-EXPORTED R-A-FIELDS",
        ),
        CoverPointDef(
            "a_wait_cycles",
            {
                "immediate": Bin.values(0),
                "single_hold": Bin.values(1),
                "multi_hold": Bin.range(2, 1_000_000),
            },
            description="C-A-STABLE S-A-STABLE R-A-STABLE",
        ),
        CoverPointDef(
            "a_latency",
            {
                "min_two": Bin.values(2),
                "extended": Bin.range(3, 1_000_000),
            },
            description="C-A-ORDER S-A-ORDER R-A-ORDER",
        ),
        CoverPointDef(
            "a_delivery_count",
            {
                "first_four": Bin.range(1, 4),
                "wrapped_gt4": Bin.range(5, 10_000_000),
            },
            description="C-A-EDGE S-A-EDGE-WRAP R-A-EDGE",
        ),
        CoverPointDef(
            "a_param",
            {"zero": Bin.values(0)},
            description="C-A-FIELDS S-A-FIELDS-EXPORTED R-A-FIELDS",
        ),
        CoverPointDef(
            "a_corrupt",
            {"zero": Bin.values(0)},
            description="C-A-FIELDS S-A-FIELDS-EXPORTED R-A-FIELDS",
        ),
    ),
    description=(
        "G-A-BUFFER 交付事务覆盖（每次真实 A 交付握手并经独立 scoreboard 比较后 sample）："
        "a_user 编码 NC*2+MM；a_address_class 为 48 位 address 取值域；"
        "a_wait_cycles 为输出 valid&&!ready 的等待拍数；a_latency 为接受沿到交付沿拍数"
        "（推断最小 2 拍，背压可延长）；a_delivery_count 为累计交付序号（>4 证明指针回绕）；"
        "a_param/a_corrupt 为顶层导出常量检查。"
        " C-A-ORDER C-A-FIELDS C-A-STABLE C-A-EDGE S-A-ORDER S-A-FIELDS-EXPORTED "
        "S-A-STABLE S-A-EDGE-WRAP R-A-ORDER R-A-FIELDS R-A-STABLE R-A-EDGE"
    ),
)

D_CYCLE = CoverGroupDef(
    "d_cycle",
    (
        CoverPointDef(
            "d_handshake",
            {
                "idle": Bin.values(0),
                "accept_only": Bin.values(1),
                "deliver_only": Bin.values(2),
                "both": Bin.values(3),
            },
            description="C-D-ORDER C-D-EDGE S-D-ORDER S-D-EDGE R-D-ORDER R-D-EDGE",
        ),
        CoverPointDef(
            "d_inflight",
            {
                "zero": Bin.values(0),
                "one": Bin.values(1),
                "two": Bin.values(2),
            },
            description="C-D-ORDER C-D-READY C-D-EDGE S-D-ORDER S-D-READY S-D-EDGE R-D-ORDER R-D-READY R-D-EDGE",
        ),
    ),
    description=(
        "G-D-BUFFER 周期级覆盖（Monitor 每拍真实握手快照，独立比较后 sample）："
        "d_handshake 编码 bit0=接受(auto_out_d_valid&&auto_out_d_ready)、"
        "bit1=隐式交付(auto_in_d_valid，无 auto_in_d_ready)；d_inflight 为独立 "
        "scoreboard 在途数（推断可达域 0..2，结构 4 项满不可达）。"
        " C-D-ORDER C-D-READY C-D-EDGE S-D-ORDER S-D-READY S-D-EDGE "
        "R-D-ORDER R-D-READY R-D-EDGE"
    ),
)

D_DELIVERY = CoverGroupDef(
    "d_delivery",
    (
        CoverPointDef(
            "d_source",
            {"zero": Bin.values(0), "one": Bin.values(1)},
            description="C-D-FIELDS S-D-FIELDS-EXPORTED R-D-FIELDS",
        ),
        CoverPointDef(
            "d_denied",
            {"ok": Bin.values(0), "denied": Bin.values(1)},
            description="C-D-FIELDS S-D-FIELDS-EXPORTED R-D-FIELDS",
        ),
        CoverPointDef(
            "d_corrupt",
            {"clean": Bin.values(0), "corrupt": Bin.values(1)},
            description="C-D-FIELDS S-D-FIELDS-EXPORTED R-D-FIELDS",
        ),
        CoverPointDef(
            "d_control",
            {
                "c0": Bin.values(0),
                "c1": Bin.values(1),
                "c2": Bin.values(2),
                "c3": Bin.values(3),
                "c4": Bin.values(4),
                "c5": Bin.values(5),
                "c6": Bin.values(6),
                "c7": Bin.values(7),
            },
            description="C-D-FIELDS S-D-FIELDS-EXPORTED R-D-FIELDS",
        ),
        CoverPointDef(
            "d_data_class",
            {
                "zero": Bin.values(0),
                "low_32": Bin.range(1, 0xFFFF_FFFF),
                "high_64": Bin.range(0x1_0000_0000, 0xFFFF_FFFF_FFFF_FFFF),
            },
            description="C-D-FIELDS S-D-FIELDS-EXPORTED R-D-FIELDS",
        ),
        CoverPointDef(
            "d_delivery_count",
            {
                "first_two": Bin.range(1, 2),
                "wrapped_gt2": Bin.range(3, 10_000_000),
            },
            description="C-D-EDGE S-D-EDGE R-D-EDGE",
        ),
        CoverPointDef(
            "d_accept_run",
            {
                "single": Bin.values(1),
                "back_to_back": Bin.values(2),
                "burst": Bin.range(3, 10_000),
            },
            description="C-D-ORDER C-D-EDGE S-D-ORDER S-D-EDGE R-D-ORDER R-D-EDGE",
        ),
        CoverPointDef(
            "d_latency",
            {"two_cycles": Bin.values(2)},
            description="C-D-ORDER S-D-ORDER R-D-ORDER",
        ),
    ),
    description=(
        "G-D-BUFFER 交付事务覆盖（每个 auto_in_d_valid=1 上升沿经独立 scoreboard 比较后 sample）："
        "d_control 编码 source|(denied<<1)|(corrupt<<2) 覆盖 8 种组合；"
        "d_data_class 为 64 位 data 取值域；d_delivery_count 为累计交付序号（>2 证明指针回绕）；"
        "d_accept_run 为该项接受时连续接受拍数（单拍/背靠背/突发）；d_latency 为接受沿到交付沿"
        "拍数（推断恒 2 拍）。"
        " C-D-ORDER C-D-FIELDS C-D-EDGE S-D-ORDER S-D-FIELDS-EXPORTED S-D-EDGE "
        "R-D-ORDER R-D-FIELDS R-D-EDGE"
    ),
)

RESET_STATE = CoverGroupDef(
    "reset_state",
    (
        CoverPointDef(
            "reset_phase",
            {"asserted": Bin.values(1), "released": Bin.values(2)},
            description="C-RESET-STATE S-RESET-STATE R-RESET-STATE",
        ),
        CoverPointDef(
            "reset_a_occupancy",
            {
                "empty": Bin.values(0),
                "partial": Bin.range(1, 3),
                "full": Bin.values(4),
            },
            description="C-RESET-STATE S-RESET-STATE R-RESET-STATE",
        ),
        CoverPointDef(
            "reset_d_occupancy",
            {
                "empty": Bin.values(0),
                "in_flight": Bin.range(1, 2),
            },
            description="C-RESET-STATE S-RESET-STATE R-RESET-STATE",
        ),
        CoverPointDef(
            "reset_controls",
            {"outputs_quiet_ready_high": Bin.values(1)},
            description="C-RESET-STATE S-RESET-STATE R-RESET-STATE",
        ),
    ),
    description=(
        "G-RESET 复位状态覆盖（在 reset 拉高与释放事件采样；asserted 时记录复位前在途占用，"
        "released 时记录释放后状态 0 与已核对的控制信号 auto_out_a_valid=0/auto_in_d_valid=0/"
        "auto_in_a_ready=1/auto_out_d_ready=1）。payload 不保证 O-B-RESET-PAYLOAD 不设 bin；"
        "在途取消语义 S-RESET-CANCEL 保持 DEFERRED。"
        " C-RESET-STATE S-RESET-STATE R-RESET-STATE"
    ),
)

RESET_RECOVERY = CoverGroupDef(
    "reset_recovery",
    (
        CoverPointDef(
            "reset_recovery",
            {"new_a_after_reset": Bin.values(1), "new_d_after_reset": Bin.values(2)},
            description="C-RESET-STATE S-RESET-STATE R-RESET-STATE",
        ),
    ),
    description=(
        "G-RESET 复位释放后新事务转发覆盖（复位后新 A 交付与新 D 交付各计一次，"
        "经独立 scoreboard 比较后 sample）。 C-RESET-STATE S-RESET-STATE R-RESET-STATE"
    ),
)

CHANNEL_INDEP = CoverGroupDef(
    "channel_indep",
    (
        CoverPointDef(
            "concurrent_mode",
            {
                "a_backpressure_with_d_stream": Bin.values(1),
                "d_burst_with_a_stream": Bin.values(2),
            },
            description="C-CHANNEL-INDEP S-CHANNEL-INDEP R-CHANNEL-INDEP",
        ),
    ),
    description=(
        "G-CHANNEL-INDEP 通道独立性覆盖（两通道并发且独立 scoreboard 比较通过后 sample）："
        "模式 1=A 背压(auto_out_a_ready=0 至满)与 D 持续流并发；模式 2=D 突发与 A 连续流并发。"
        " C-CHANNEL-INDEP S-CHANNEL-INDEP R-CHANNEL-INDEP"
    ),
)

# ---------------------------------------------------------------------------
# Auxiliary self-check group (capture=False, local sampling only).
# ---------------------------------------------------------------------------

COVERAGE_SELFCHECK = CoverGroupDef(
    "coverage_model_selfcheck",
    (
        CoverPointDef(
            "scenario_ids",
            {"all_active_linked": Bin.values(1)},
            description="自检：全部 active 场景均在正式覆盖组描述中可追溯",
        ),
        CoverPointDef(
            "checkpoint_ids",
            {"all_checkpoints_linked": Bin.values(1)},
            description="自检：全部 checkpoint 均在正式覆盖组描述中可追溯",
        ),
        CoverPointDef(
            "requirement_ids",
            {"all_requirements_linked": Bin.values(1)},
            description="自检：全部 requirement 均在正式覆盖组描述中可追溯",
        ),
        CoverPointDef(
            "deferred_ids",
            {"all_nonactive_disposed": Bin.values(1)},
            description="自检：全部 deferred/gap/out-of-domain 场景均在 DEFERRED_SCENARIOS 中登记依据与承接方",
        ),
        CoverPointDef(
            "negative_control",
            {"detects_unmatched": Bin.values(1)},
            description="自检：错误样本不命中 bin，可被 report() 识别",
        ),
    ),
    description="辅助自检组（capture=False，仅局部采样与断言，不计入正式功能覆盖）",
)

# ---------------------------------------------------------------------------
# Group registries.
# ---------------------------------------------------------------------------

FORMAL_GROUP_DEFS = {
    "a_signal": A_SIGNAL,
    "d_signal": D_SIGNAL,
    "a_cycle": A_CYCLE,
    "a_delivery": A_DELIVERY,
    "d_cycle": D_CYCLE,
    "d_delivery": D_DELIVERY,
    "reset_state": RESET_STATE,
    "reset_recovery": RESET_RECOVERY,
    "channel_indep": CHANNEL_INDEP,
}

MONITOR_GROUP_DEFS = {
    "a_cycle": A_CYCLE,
    "a_delivery": A_DELIVERY,
    "d_cycle": D_CYCLE,
    "d_delivery": D_DELIVERY,
    "reset_state": RESET_STATE,
    "reset_recovery": RESET_RECOVERY,
    "channel_indep": CHANNEL_INDEP,
}


def bind_signal_groups(clock, pins):
    """Instantiate and bind the signal-direct coverage groups.

    The returned groups are meant to be handed to
    Execution(backend, coverage=groups) by the environment stage. The
    trigger is the real rising edge of the DUT clock and every field maps to
    the real top-level pin named after the coverage point.
    """
    missing = [name for name in A_SIGNAL_FIELDS + D_SIGNAL_FIELDS if name not in pins]
    if missing:
        raise KeyError(f"missing real DUT pins for signal coverage: {missing}")
    a_group = A_SIGNAL.instantiate(f"{INSTANCE_PREFIX}.a_signal")
    a_group.bind(
        trigger=RisingEdge(clock),
        fields={name: pins[name] for name in A_SIGNAL_FIELDS},
        strategy="auto",
    )
    d_group = D_SIGNAL.instantiate(f"{INSTANCE_PREFIX}.d_signal")
    d_group.bind(
        trigger=RisingEdge(clock),
        fields={name: pins[name] for name in D_SIGNAL_FIELDS},
        strategy="auto",
    )
    return [a_group, d_group]


def signal_coverage_execution(backend, clock, pins, **kwargs):
    """Build an Execution that owns the direct-signal coverage groups."""
    return Execution(backend, coverage=bind_signal_groups(clock, pins), **kwargs)


def instantiate_monitor_groups():
    """Create fresh Monitor-sampled formal groups for one Execution."""
    return {
        key: definition.instantiate(f"{INSTANCE_PREFIX}.{key}")
        for key, definition in MONITOR_GROUP_DEFS.items()
    }


def sample_snapshot(group, payload, *, metadata=None):
    """Single consumption-path sampling entry used after independent compare."""
    return group.sample(payload, metadata=metadata)


def instantiate_selfcheck_group():
    """Create the capture=False auxiliary self-check group."""
    return COVERAGE_SELFCHECK.instantiate(
        f"{INSTANCE_PREFIX}.coverage_selfcheck",
        capture=False,
    )


# ---------------------------------------------------------------------------
# Payload builders (classification only; all inputs are real observed
# snapshots or independent scoreboard state computed in the monitor/checker).
# ---------------------------------------------------------------------------

def a_cycle_payload(*, accepted, delivered, inflight, ready):
    """Build the A_CYCLE payload from one real per-cycle snapshot."""
    if inflight < 0:
        raise ValueError(f"negative A inflight count: {inflight}")
    return {
        "a_handshake": (1 if accepted else 0) | (2 if delivered else 0),
        "a_inflight": inflight,
        "a_boundary": 2 if not ready else (0 if inflight == 0 else 1),
    }


def a_delivery_payload(
    *,
    address,
    user_nc,
    user_mm,
    param,
    corrupt,
    wait_cycles,
    latency_cycles,
    delivery_count,
):
    """Build the A_DELIVERY payload from one compared delivery snapshot."""
    if not 0 <= address <= 0xFFFF_FFFF_FFFF:
        raise ValueError(f"A address outside 48-bit range: {address}")
    if wait_cycles < 0 or latency_cycles < 1 or delivery_count < 1:
        raise ValueError(
            f"invalid A delivery counters: wait={wait_cycles} "
            f"latency={latency_cycles} count={delivery_count}"
        )
    return {
        "a_user": ((int(bool(user_nc)) & 1) << 1) | (int(bool(user_mm)) & 1),
        "a_address_class": address,
        "a_wait_cycles": wait_cycles,
        "a_latency": latency_cycles,
        "a_delivery_count": delivery_count,
        "a_param": int(param),
        "a_corrupt": int(bool(corrupt)),
    }


def d_cycle_payload(*, accepted, delivered, inflight):
    """Build the D_CYCLE payload from one real per-cycle snapshot."""
    if inflight < 0:
        raise ValueError(f"negative D inflight count: {inflight}")
    return {
        "d_handshake": (1 if accepted else 0) | (2 if delivered else 0),
        "d_inflight": inflight,
    }


def d_delivery_payload(
    *,
    source,
    denied,
    corrupt,
    data,
    delivery_count,
    accept_run,
    latency_cycles,
):
    """Build the D_DELIVERY payload from one compared delivery snapshot."""
    if not 0 <= data <= 0xFFFF_FFFF_FFFF_FFFF:
        raise ValueError(f"D data outside 64-bit range: {data}")
    if delivery_count < 1 or accept_run < 1 or latency_cycles < 1:
        raise ValueError(
            f"invalid D delivery counters: count={delivery_count} "
            f"accept_run={accept_run} latency={latency_cycles}"
        )
    src = int(bool(source))
    den = int(bool(denied))
    cor = int(bool(corrupt))
    return {
        "d_source": src,
        "d_denied": den,
        "d_corrupt": cor,
        "d_control": src | (den << 1) | (cor << 2),
        "d_data_class": data,
        "d_delivery_count": delivery_count,
        "d_accept_run": accept_run,
        "d_latency": latency_cycles,
    }


def reset_payload(*, phase, a_occupancy, d_occupancy, controls_ok):
    """Build the RESET_STATE payload for a reset assert/release event."""
    if phase not in {"asserted", "released"}:
        raise ValueError(f"unknown reset phase: {phase!r}")
    if a_occupancy < 0 or d_occupancy < 0:
        raise ValueError(
            f"negative reset occupancy: a={a_occupancy} d={d_occupancy}"
        )
    return {
        "reset_phase": 1 if phase == "asserted" else 2,
        "reset_a_occupancy": a_occupancy,
        "reset_d_occupancy": d_occupancy,
        "reset_controls": 1 if controls_ok else 0,
    }


def reset_recovery_payload(*, channel):
    """Build the RESET_RECOVERY payload for a post-reset compared delivery."""
    if channel not in {"a", "d"}:
        raise ValueError(f"unknown reset recovery channel: {channel!r}")
    return {"reset_recovery": 1 if channel == "a" else 2}


def channel_indep_payload(*, mode):
    """Build the CHANNEL_INDEP payload for a checked concurrent mode."""
    if mode not in {"a_backpressure_with_d_stream", "d_burst_with_a_stream"}:
        raise ValueError(f"unknown channel-independence mode: {mode!r}")
    return {"concurrent_mode": 1 if mode == "a_backpressure_with_d_stream" else 2}


# ---------------------------------------------------------------------------
# Point semantics: legal stimulus, sampling phase, valid condition and
# comparison location for every formal coverage group/point. The independent
# comparison itself lives in the checker/scoreboard implemented in the
# environment/model stages; a bin hit never replaces that comparison.
# ---------------------------------------------------------------------------

POINT_SEMANTICS = {
    "a_signal": {
        "legal_stimulus": "复位释放后上游在 auto_in_a 提交合法 A 请求，下游 auto_out_a_ready 背压/握手（S-A-ORDER、S-A-FIELDS-EXPORTED、S-A-BACKPRESSURE、S-A-STABLE、S-A-EDGE-*）",
        "sampling_phase": "posedge clock，bind(trigger=RisingEdge(clock), fields=真实引脚) 由 Execution(coverage=...) 管理",
        "valid_condition": "复位释放后的每个时钟上升沿；直接采样顶层真实引脚值",
        "comparison_location": "独立 A 输入 FIFO scoreboard 在 auto_out_a_valid&&auto_out_a_ready 握手沿逐字段比较；本组仅观察引脚，不替代比较",
        "points": {
            "auto_in_a_ready": "backpressure bin 仅在首级满(在途 4)时出现，对应 S-A-BACKPRESSURE/S-A-EDGE-EMPTY-FULL",
            "auto_out_a_valid": "idle/valid 覆盖空队列无多余 valid 与非空交付，对应 S-A-ORDER/S-A-STABLE",
            "auto_out_a_bits_param": "导出常量 param==0，每次交付比较时核对，对应 S-A-FIELDS-EXPORTED",
            "auto_out_a_bits_corrupt": "导出常量 corrupt==0，每次交付比较时核对，对应 S-A-FIELDS-EXPORTED",
        },
    },
    "d_signal": {
        "legal_stimulus": "复位释放后下游在 auto_out_d 提交合法 D 响应，上游按 auto_in_d_valid 隐式接收（S-D-ORDER、S-D-FIELDS-EXPORTED、S-D-READY、S-D-EDGE）",
        "sampling_phase": "posedge clock，bind(trigger=RisingEdge(clock), fields=真实引脚) 由 Execution(coverage=...) 管理",
        "valid_condition": "复位期间与复位释放后的每个时钟上升沿；auto_out_d_ready 仅设可达 ready=1 bin，结构满背压不设 bin",
        "comparison_location": "独立 D 输入 FIFO scoreboard 在每个 auto_in_d_valid=1 上升沿逐字段比较；本组仅观察引脚，不替代比较",
        "points": {
            "auto_out_d_ready": "核对所有可达周期（含复位期间/释放后）ready=1，对应 S-D-READY；ready=0 属 S-D-FULL-BACKPRESSURE-OOD 不设 bin",
            "auto_in_d_valid": "idle/valid 覆盖空队列无多余有效周期与逐项交付，对应 S-D-ORDER/S-D-EDGE",
        },
    },
    "a_cycle": {
        "legal_stimulus": "合法 A 请求流与任意下游 auto_out_a_ready 组合（连续流、间歇流、背压后恢复、同拍入出、指针回绕）",
        "sampling_phase": "Monitor 在每个 posedge clock 捕获真实握手快照并完成独立比较后 sample 一次",
        "valid_condition": "无复位（或复位释放后）的每个时钟上升沿；inflight 为独立 scoreboard 在途计数，非 DUT 内部状态",
        "comparison_location": "checker/scoreboard 在同一消费路径逐拍核对 auto_in_a_ready 与在途状态、逐项比较输出后再 sample",
        "points": {
            "a_handshake": "编码 bit0=接受(valid&&ready)、bit1=交付(valid&&ready)；both 对应 S-A-EDGE-SIMUL，idle 对应空队列周期",
            "a_inflight": "0..4 覆盖空/1/2/3/满边界；4 为推断容量，由 S-A-BACKPRESSURE/S-A-EDGE-EMPTY-FULL 驱动",
            "a_boundary": "ready==0 归 full_backpressure；ready==1 且在途 0 归 empty、在途>0 归 partial，覆盖空/满边界",
        },
    },
    "a_delivery": {
        "legal_stimulus": "可区分 address 与 user 组合的合法 A 请求，穿插背压、同拍与累计超过 4 项的连续流（S-A-ORDER、S-A-FIELDS-EXPORTED、S-A-STABLE、S-A-EDGE-WRAP）",
        "sampling_phase": "Monitor 在 auto_out_a_valid&&auto_out_a_ready 交付握手沿捕获输出快照，独立比较通过后 sample 一次",
        "valid_condition": "仅真实交付握手沿采样；字段来自接受历史对应的期望项与实际端口快照，无无效周期 payload",
        "comparison_location": "独立输入 FIFO scoreboard 逐身份/逐字段比较 address、user、param、corrupt 并结清在途项后 sample",
        "points": {
            "a_user": "编码 NC*2+MM 覆盖 00/01/10/11 四种导出 user 组合",
            "a_address_class": "48 位 address 分 zero/low_32/high_48 三段互斥取值域",
            "a_wait_cycles": "输出 valid&&!ready 等待拍数 0/1/>=2，覆盖 immediate/single_hold/multi_hold",
            "a_latency": "接受沿到交付沿拍数，min_two=2 为推断最小延迟，extended>=3 由背压产生",
            "a_delivery_count": "累计交付序号 <=4 与 >4，后者证明两级 2 项队列 1 位指针多次回绕",
            "a_param": "顶层导出常量 param==0，每次交付逐位比较",
            "a_corrupt": "顶层导出常量 corrupt==0，每次交付逐位比较",
        },
    },
    "d_cycle": {
        "legal_stimulus": "合法 D 响应流：单拍、背靠背、突发与间歇输入（S-D-ORDER、S-D-READY、S-D-EDGE）",
        "sampling_phase": "Monitor 在每个 posedge clock 捕获真实握手快照并完成独立比较后 sample 一次",
        "valid_condition": "无复位的每个时钟上升沿；d_inflight 为独立 scoreboard 在途计数（可达域 0..2）",
        "comparison_location": "checker/scoreboard 逐拍核对 auto_out_d_ready==1、隐式交付顺序与在途状态后再 sample",
        "points": {
            "d_handshake": "编码 bit0=接受(out_d_valid&&out_d_ready)、bit1=隐式交付(in_d_valid，无 in_d_ready)",
            "d_inflight": "0/1/2 覆盖空、单项在途与背靠背两项在途；结构 4 项满不可达不设 bin",
        },
    },
    "d_delivery": {
        "legal_stimulus": "可区分 source/denied/corrupt 与多组 data 的合法 D 响应，覆盖 8 种控制组合、单拍/背靠背/突发与累计超过 2 项（S-D-ORDER、S-D-FIELDS-EXPORTED、S-D-EDGE）",
        "sampling_phase": "Monitor 在每个 auto_in_d_valid=1 上升沿捕获输出快照，独立比较通过后 sample 一次",
        "valid_condition": "仅 auto_in_d_valid=1 的有效交付沿采样；空队列不采样，无效周期 payload 不参与",
        "comparison_location": "独立输入 FIFO scoreboard 逐身份/逐字段比较 source、denied、data、corrupt 并结清在途项后 sample",
        "points": {
            "d_source": "导出 source 0/1 逐位透传",
            "d_denied": "导出 denied 0/1 逐位透传",
            "d_corrupt": "导出 corrupt 0/1 逐位透传",
            "d_control": "编码 source|(denied<<1)|(corrupt<<2) 覆盖 0..7 全部控制组合",
            "d_data_class": "64 位 data 分 zero/low_32/high_64 三段互斥取值域",
            "d_delivery_count": "累计交付序号 <=2 与 >2，后者证明 D 通道每级 2 项队列指针回绕",
            "d_accept_run": "该项接受时连续接受拍数 1/2/>=3，覆盖单拍、背靠背与突发",
            "d_latency": "接受沿到交付沿拍数恒 2 的推断时序观察，异常会 unmatched 而不伪造命中",
        },
    },
    "reset_state": {
        "legal_stimulus": "在 A/D 队列空、非空/满状态时异步拉高 reset 若干拍后释放（S-RESET-STATE）",
        "sampling_phase": "Monitor 在 reset 拉高事件与释放事件各采样一次",
        "valid_condition": "asserted 时记录复位前在途占用；released 时记录释放后状态 0 与已核对控制信号；payload 不保证不采样",
        "comparison_location": "checker/scoreboard 核对 reset 期间 auto_out_a_valid=0、auto_in_d_valid=0、auto_in_a_ready=1、auto_out_d_ready=1 后 sample；在途取消语义不判定",
        "points": {
            "reset_phase": "asserted=1 / released=2 区分复位事件相位",
            "reset_a_occupancy": "复位前 A 在途 0/1..3/4 覆盖空/部分/满前态",
            "reset_d_occupancy": "复位前 D 在途 0/1..2 覆盖空/在途前态",
            "reset_controls": "仅当四项控制信号均符合预期时记 1；否则记 0 为 unmatched 不伪造命中",
        },
    },
    "reset_recovery": {
        "legal_stimulus": "复位释放后提交新的可区分 A 请求与 D 响应并完成交付（S-RESET-STATE）",
        "sampling_phase": "Monitor 在复位释放后首个新 A 交付握手沿与新 D 有效交付沿各采样一次",
        "valid_condition": "仅在 reset 释放后且经独立 scoreboard 比较通过的新事务交付时采样",
        "comparison_location": "独立 scoreboard 在复位时清空在途预期，以复位后新接受历史重建比较并结清后 sample",
        "points": {
            "reset_recovery": "new_a_after_reset=1 / new_d_after_reset=2 覆盖复位后两通道新事务转发",
        },
    },
    "channel_indep": {
        "legal_stimulus": "无复位条件下同时注入 A 与 D 可区分流量，并分别构造 A 背压+D 持续流、D 突发+A 连续流两种组合（S-CHANNEL-INDEP）",
        "sampling_phase": "Monitor/checker 在并发组合经两通道独立 scoreboard 比较通过后 sample 一次",
        "valid_condition": "两通道均存在真实流量且并发组合满足对应模式；跨通道干扰会导致比较失败而非命中",
        "comparison_location": "两个独立 FIFO scoreboard 分别核对 A/D 接受与交付序列，并检查一侧背压不改变另一侧控制与顺序后 sample",
        "points": {
            "concurrent_mode": "模式 1=A 背压与 D 持续流并发；模式 2=D 突发与 A 连续流并发，覆盖场景完成义务两种组合",
        },
    },
}
