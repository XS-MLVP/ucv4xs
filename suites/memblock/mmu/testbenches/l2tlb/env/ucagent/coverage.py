"""L2TLB 功能覆盖模型（阶段 15 修订为端口可观察口径）。

依据：
- `ut_project/docs/spec/design/L2TLB.md` 的 FG/FC/CK 与可观察性结论；
- `ut_project/docs/spec/verification/L2TLB.md` 的场景、结果域与观察限制；
- `L2TLB/component_spec.md` 的 P-LOOKUP/P-MEM/P-RETIRE/P-DRAIN 与 COV-* 定义。

本模型只声明可从 L2TLB 顶层端口与独立端口模型观察/推断的分箱。阶段 15
复核发现原模型中以下条件在顶层合法激励或已导出端口下不可观察/不可达，
因此不再作为正式必达分箱（保留为规格残余并记录在 `docs/reviews/`）：
- 40 项重查队列满标志（合法顶层激励下队列占用上界 39，见验证规格观察限制）；
- 预取来源 2、旁路 hptw_bypassed、内部仲裁器原始信号等无顶层导出端口；
- 同号 A 置位与 D 尾拍清位发生在同一源的同一拍（顺序遍历器不复用未释放源号）；
- 单一源 0..5 的内部分别编号（顶层仅按“末级/位图编号源”聚合观察）；
- COV-COUNT 单/双路与来源的完整笛卡尔积及 COV-SAFE 状态×相位的不可达组合。
正式组的 `goal` 仍为 100；每项分箱由真实 DUT 快照在 Monitor 观察路径采样。
"""

from toffee import Bin, CoverGroupDef, CoverPointDef, CrossDef


INACTIVE = "inactive"


# ---------------------------------------------------------------------------
# FC-ADMIT：请求准入与等待保持（CK-HOLD、CK-WAIT、COV-WAIT）
# ---------------------------------------------------------------------------
ADMIT = CoverGroupDef(
    "l2tlb_admit",
    (
        CoverPointDef(
            "q0_accept",
            {"accepted": Bin.values(1), "wait": Bin.values(0)},
            description="[CK-HOLD] Q0 有效时上升沿接受或未就绪等待保持",
        ),
        CoverPointDef(
            "q1_accept",
            {"accepted": Bin.values(1), "wait": Bin.values(0)},
            description="[CK-HOLD] Q1 有效时上升沿接受或未就绪等待保持",
        ),
        CoverPointDef(
            "priority",
            {
                "q0_only": Bin.values("q0_only"),
                "q1_only": Bin.values("q1_only"),
                "both_q0_wins": Bin.values("both_q0_wins"),
            },
            description="[CK-HOLD] 同拍竞争 Q0 优先且每拍每路至多接受一次",
        ),
        CoverPointDef(
            "wait_len",
            {"wait_1": Bin.values(1), "wait_ge2": Bin.range(2, 1000000)},
            description="[CK-WAIT] COV-WAIT Q1 有效未就绪连续等待长度 1 拍与至少 2 拍",
        ),
        CoverPointDef(
            "wait_state",
            {"empty": Bin.values("empty"), "mid": Bin.values("mid")},
            description="[CK-WAIT] COV-WAIT Q1 等待时可观察重查队列占用：空或中间（满不可达）",
        ),
        CoverPointDef(
            "wait_compete",
            {"with_q0": Bin.values("with_q0"), "without_q0": Bin.values("without_q0")},
            description="[CK-WAIT] COV-WAIT Q1 等待时是否同时存在 Q0 有效竞争",
        ),
    ),
    crosses=(
        CrossDef(
            "wait_len_x_state",
            ("wait_len", "wait_state"),
            description="[CK-WAIT] COV-WAIT 等待长度与空/中间队列占用交叉",
        ),
        CrossDef(
            "wait_len_x_compete",
            ("wait_len", "wait_compete"),
            description="[CK-WAIT] COV-WAIT 等待长度与 Q0 竞争交叉",
        ),
    ),
    description="FC-ADMIT 请求准入与等待保持（端口可观察分箱）",
    goal=100.0,
)


# ---------------------------------------------------------------------------
# FC-LOOKUP：共享查询与缺失分流（CK-ARB）
# ---------------------------------------------------------------------------
LOOKUP = CoverGroupDef(
    "l2tlb_lookup",
    (
        CoverPointDef(
            "lookup_source",
            {"q0": Bin.values("q0"), "q1": Bin.values("q1")},
            description="[CK-ARB] 需求请求来源端口号 0/1（预取来源 2 未导出，未证明）",
        ),
        CoverPointDef(
            "lookup_route",
            {
                "demand": Bin.values("demand"),
                "queue_head": Bin.values("queue_head"),
                "stage2_ptw": Bin.values("stage2_ptw"),
                "ptw_handover": Bin.values("ptw_handover"),
            },
            description="[CK-ARB] 共享查询与缺失分流端口后果：新需求/重查队首/二阶段遍历/遍历转交末级",
        ),
        CoverPointDef(
            "lookup_outcome",
            {
                "hit": Bin.values("hit"),
                "miss_normal": Bin.values("miss_normal"),
                "miss_stage2": Bin.values("miss_stage2"),
                "miss_last": Bin.values("miss_last"),
                "requeue": Bin.values("requeue"),
            },
            description="[CK-ARB] 命中、普通/二阶段/末级缺失与重查路径的端口可见后果",
        ),
    ),
    description="FC-LOOKUP 共享查询与缺失分流（端口可观察后果）",
    goal=100.0,
)


# ---------------------------------------------------------------------------
# FC-QUEUE：重查队列（CK-QUEUE）
# ---------------------------------------------------------------------------
QUEUE = CoverGroupDef(
    "l2tlb_queue",
    (
        CoverPointDef(
            "queue_state",
            {"empty": Bin.values("empty"), "mid": Bin.values("mid")},
            description="[CK-QUEUE] 重查队列占用状态：空或中间（40 满标志不可达）",
        ),
        CoverPointDef(
            "queue_op",
            {
                "enqueue": Bin.values("enqueue"),
                "dequeue": Bin.values("dequeue"),
                "simultaneous": Bin.values("simultaneous"),
                "flush": Bin.values("flush"),
            },
            description="[CK-QUEUE] 入队、出队、同拍入出与刷新清队事件",
        ),
        CoverPointDef(
            "queue_boundary",
            {
                "empty_no_pass": Bin.values("empty_no_pass"),
                "fifo_head_match": Bin.values("fifo_head_match"),
                "fields_saved": Bin.values("fields_saved"),
                "no_credit_recheck": Bin.values("no_credit_recheck"),
                "wrap_39_to_0": Bin.values("wrap_39_to_0"),
            },
            description="[CK-QUEUE] 空队不直通、FIFO 队首、入队字段保存、不重复占信用与指针回绕",
        ),
    ),
    description="FC-QUEUE 重查队列（空/中间状态、入出/刷新、FIFO/回绕/字段保存）",
    goal=100.0,
)


# ---------------------------------------------------------------------------
# FC-READ：读仲裁、对齐、拍数与拼接（CK-READ、COV-READ）
# ---------------------------------------------------------------------------
READ = CoverGroupDef(
    "l2tlb_read",
    (
        CoverPointDef(
            "a_align",
            {"aligned": Bin.values("aligned")},
            description="[CK-READ] A 握手地址低 6 位清零",
        ),
        CoverPointDef(
            "read_source",
            {
                "last_level": Bin.values("last_level"),
                "normal_ptw_6": Bin.values("normal_ptw_6"),
                "stage2_ptw_7": Bin.values("stage2_ptw_7"),
            },
            description="[CK-READ] 读源号分配：0-5 末级/位图编号源、6 普通遍历、7 二阶段遍历",
        ),
        CoverPointDef(
            "d_beats",
            {"single": Bin.values("single"), "double": Bin.values("double")},
            description="[CK-READ] D 单拍与双拍按 opcode 最低位与 size 编码判定",
        ),
        CoverPointDef(
            "d_tail_source",
            {
                "tail_source_6": Bin.values("tail_source_6"),
                "tail_source_7": Bin.values("tail_source_7"),
                "tail_last_level": Bin.values("tail_last_level"),
            },
            description="[CK-READ] COV-READ 已登记读的 D 尾拍：源 6、源 7、末级",
        ),
        CoverPointDef(
            "d_tail_gap",
            {"no_gap": Bin.values("no_gap"), "gap": Bin.values("gap")},
            description="[CK-READ] COV-READ 双拍 D 尾拍节拍间隙：无间隙/有间隙",
        ),
        CoverPointDef(
            "read_arb",
            {
                "normal_ptw": Bin.values("normal_ptw"),
                "last_level": Bin.values("last_level"),
                "stage2_ptw": Bin.values("stage2_ptw"),
            },
            description="[CK-READ] 读仲裁获选来源：普通遍历、末级/位图编号源、二阶段遍历",
        ),
        CoverPointDef(
            "read_gate",
            {
                "flush_gate": Bin.values("flush_gate"),
                "wfi_gate": Bin.values("wfi_gate"),
                "open": Bin.values("open"),
            },
            description="[CK-READ] 刷新/延迟休眠门控阻止新读与正常开放读",
        ),
    ),
    crosses=(
        CrossDef(
            "d_tail_source_x_gap",
            ("d_tail_source", "d_tail_gap"),
            description="[CK-READ] COV-READ D 尾拍来源与双拍节拍间隙交叉",
        ),
    ),
    description="FC-READ 读仲裁与拼接（A 对齐/源号、D 单双拍与尾拍来源/间隙、仲裁与门控）",
    goal=100.0,
)


# ---------------------------------------------------------------------------
# FC-TRACK：读源号跟踪（CK-TRACK）
# ---------------------------------------------------------------------------
TRACK = CoverGroupDef(
    "l2tlb_track",
    (
        CoverPointDef(
            "track_event",
            {
                "set": Bin.values("set"),
                "clear": Bin.values("clear"),
                "no_unreleased_reuse": Bin.values("no_unreleased_reuse"),
            },
            description="[CK-TRACK] A 握手置等待位、D 尾拍清等待位、未释放不复用",
        ),
        CoverPointDef(
            "cancel_state",
            {
                "cancel_until_tail": Bin.values("cancel_until_tail"),
                "late_no_refill": Bin.values("late_no_refill"),
            },
            description="[CK-TRACK] 刷新取消保持到 D 尾拍与迟到读不回填（间接后果）",
        ),
        CoverPointDef(
            "track_source",
            {
                "last_level": Bin.values("last_level"),
                "normal_ptw_6": Bin.values("normal_ptw_6"),
                "stage2_ptw_7": Bin.values("stage2_ptw_7"),
            },
            description="[CK-TRACK] 读源号分类：末级编号源 0-5、普通遍历 6、二阶段遍历 7",
        ),
    ),
    description="FC-TRACK 读源号跟踪（等待位置位/清除、取消保持、回填抑制间接后果）",
    goal=100.0,
)


# ---------------------------------------------------------------------------
# FC-RETIRE：结果返回（CK-RETIRE）
# ---------------------------------------------------------------------------
RETIRE = CoverGroupDef(
    "l2tlb_retire",
    (
        CoverPointDef(
            "r0_handshake",
            {
                "consumed": Bin.values("consumed"),
                "wait": Bin.values("wait"),
                "invalid": Bin.values("invalid"),
                "ready_only": Bin.values("ready_only"),
            },
            description="[CK-RETIRE] R0 valid&&ready 才消费；等待/无效/仅 ready 不算消费",
        ),
        CoverPointDef(
            "r1_valid",
            {"valid": Bin.values("valid"), "invalid": Bin.values("invalid")},
            description="[CK-RETIRE] R1 valid 即消费且无外部背压",
        ),
        CoverPointDef(
            "retire_source",
            {
                "cache_hit": Bin.values("cache_hit"),
                "normal_ptw": Bin.values("normal_ptw"),
                "last_level": Bin.values("last_level"),
                "stage2_ptw": Bin.values("stage2_ptw"),
            },
            description="[CK-RETIRE] 返回来源：缓存命中、普通遍历、末级遍历、二阶段遍历",
        ),
        CoverPointDef(
            "retire_fields",
            {"fields_ok": Bin.values("fields_ok"), "fault_fields": Bin.values("fault_fields")},
            description="[CK-RETIRE] 消费时按来源比对正常字段或 pf/af/gpf/gaf 异常字段",
        ),
        CoverPointDef(
            "retire_pbmte",
            {"hPBMTE": Bin.values("hPBMTE"), "mPBMTE": Bin.values("mPBMTE")},
            description="[CK-RETIRE] 末级条目按请求 s2xlate 为 1/3 用 hPBMTE 其余用 mPBMTE",
        ),
        CoverPointDef(
            "retire_port",
            {"r0": Bin.values("r0"), "r1": Bin.values("r1"), "both": Bin.values("both")},
            description="[CK-RETIRE] R0/R1 返回口消费与同拍双路消费",
        ),
    ),
    description="FC-RETIRE 结果返回（R0/R1 消费事件、来源、载荷与异常字段、PBMTE 选择）",
    goal=100.0,
)


# ---------------------------------------------------------------------------
# FC-CREDIT：信用计数（CK-COUNT、COV-COUNT）
# ---------------------------------------------------------------------------
CREDIT = CoverGroupDef(
    "l2tlb_credit",
    (
        CoverPointDef(
            "consume_width",
            {"single": Bin.values("single"), "dual": Bin.values("dual")},
            description="[CK-COUNT] COV-COUNT 单路消费与两路同拍消费",
        ),
        CoverPointDef(
            "credit_event",
            {
                "inc": Bin.values("inc"),
                "dec": Bin.values("dec"),
                "dual_dec": Bin.values("dual_dec"),
                "flush_clear": Bin.values("flush_clear"),
                "reset_clear": Bin.values("reset_clear"),
                "no_consume": Bin.values("no_consume"),
            },
            description="[CK-COUNT] 信用加一、减一、减二、刷新/复位清零与仅 ready 不计数",
        ),
        CoverPointDef(
            "credit_old40",
            {"old40_blocked": Bin.values("old40_blocked")},
            description="[CK-COUNT] 旧计数 40 时本拍消费也不开放入口",
        ),
        CoverPointDef(
            "credit_outcome",
            {"ok": Bin.values("ok"), "fault": Bin.values("fault")},
            description="[CK-COUNT] 消费结果域：正常完成与故障",
        ),
        CoverPointDef(
            "credit_source",
            {
                "cache_hit": Bin.values("cache_hit"),
                "normal_ptw": Bin.values("normal_ptw"),
                "last_level": Bin.values("last_level"),
                "stage2_ptw": Bin.values("stage2_ptw"),
            },
            description="[CK-COUNT] 消费来源：缓存命中、普通遍历、末级遍历、二阶段遍历",
        ),
    ),
    crosses=(
        CrossDef(
            "consume_x_outcome",
            ("consume_width", "credit_outcome"),
            description="[CK-COUNT] COV-COUNT 单/双路消费与正常/故障结果域交叉",
        ),
    ),
    description="FC-CREDIT 信用计数（接受/消费重建、单双路、旧值 40、刷新/复位与故障来源）",
    goal=100.0,
)


# ---------------------------------------------------------------------------
# FC-FLUSH：刷新隔离（CK-SAFE、COV-SAFE）
# ---------------------------------------------------------------------------
FLUSH = CoverGroupDef(
    "l2tlb_flush",
    (
        CoverPointDef(
            "flush_gate",
            {"flush_gate_a": Bin.values("flush_gate_a"), "no_flush": Bin.values("no_flush")},
            description="[CK-SAFE] 刷新阻止 A 发出（valid 门控）与正常未门控读",
        ),
        CoverPointDef(
            "flush_clear",
            {"queue_clear": Bin.values("queue_clear"), "count_clear": Bin.values("count_clear")},
            description="[CK-SAFE] 刷新在时钟沿优先清空重查队列并将入口计数清零",
        ),
        CoverPointDef(
            "flush_drain",
            {
                "tail_accepted": Bin.values("tail_accepted"),
                "cancel_kept": Bin.values("cancel_kept"),
                "late_no_refill": Bin.values("late_no_refill"),
            },
            description="[CK-SAFE] 刷新期间接受 D 尾拍、取消保持到尾拍、旧读不回填（间接后果）",
        ),
        CoverPointDef(
            "safe_state",
            {
                "wait_nonempty": Bin.values("wait_nonempty"),
                "wait_empty": Bin.values("wait_empty"),
                "cancelled": Bin.values("cancelled"),
            },
            description="[CK-SAFE] COV-SAFE 等待位非空、已空与取消状态",
        ),
        CoverPointDef(
            "safe_phase",
            {
                "flush_on_tail": Bin.values("flush_on_tail"),
                "flush_with_request": Bin.values("flush_with_request"),
            },
            description="[CK-SAFE] COV-SAFE 刷新与末拍相位/未结请求相位",
        ),
    ),
    description="FC-FLUSH 刷新隔离（门控、排空、队列/计数清零、取消保持、回填抑制与安全相位）",
    goal=100.0,
)


# ---------------------------------------------------------------------------
# FC-WFI：休眠指示（CK-WFI）
# ---------------------------------------------------------------------------
WFI = CoverGroupDef(
    "l2tlb_wfi",
    (
        CoverPointDef(
            "wfi_req",
            {"asserted": Bin.values("asserted"), "deasserted": Bin.values("deasserted")},
            description="[CK-WFI] wfiReq 提出与撤销",
        ),
        CoverPointDef(
            "wfi_delay",
            {
                "delay1_gate_a": Bin.values("delay1_gate_a"),
                "delay2_safe": Bin.values("delay2_safe"),
            },
            description="[CK-WFI] wfiReq 寄存一拍门控 A，延迟请求与等待全空合取再寄存一拍输出 wfiSafe",
        ),
        CoverPointDef(
            "wfi_last_tail",
            {
                "last_tail_busy": Bin.values("last_tail_busy"),
                "next_edge_safe": Bin.values("next_edge_safe"),
            },
            description="[CK-WFI] 最后尾拍清等待同沿仍忙，持续请求后输出安全",
        ),
        CoverPointDef(
            "wfi_deassert",
            {"deassert_two_stage": Bin.values("deassert_two_stage")},
            description="[CK-WFI] 撤销 wfiReq 经两层寄存反映到安全端",
        ),
        CoverPointDef(
            "wfi_gate",
            {"gate_a": Bin.values("gate_a"), "no_gate": Bin.values("no_gate")},
            description="[CK-WFI] 休眠延迟请求阻止 A 发出与未休眠时允许 A",
        ),
    ),
    description="FC-WFI 休眠指示（两级延迟、A 门控、最后尾拍相位与撤销反映）",
    goal=100.0,
)


# ---------------------------------------------------------------------------
# FC-CONFIG：配置复制（CK-CONFIG）
# ---------------------------------------------------------------------------
CONFIG = CoverGroupDef(
    "l2tlb_config",
    (
        CoverPointDef(
            "config_field",
            {
                "satp": Bin.values("satp"),
                "vsatp": Bin.values("vsatp"),
                "hgatp": Bin.values("hgatp"),
                "priv": Bin.values("priv"),
                "mpbmte": Bin.values("mpbmte"),
                "hpbmt": Bin.values("hpbmt"),
                "pmm": Bin.values("pmm"),
                "mbmc": Bin.values("mbmc"),
                "pfrefresh": Bin.values("pfrefresh"),
            },
            description="[CK-CONFIG] 逐项配置输入观察到非默认变化（延迟复制效应由 CK-CONFIG 断言核对）",
        ),
        CoverPointDef(
            "flush_source",
            {
                "sfence": Bin.values("sfence"),
                "satp_changed": Bin.values("satp_changed"),
                "vsatp_changed": Bin.values("vsatp_changed"),
                "hgatp_changed": Bin.values("hgatp_changed"),
                "priv_virtChanged": Bin.values("priv_virtChanged"),
            },
            description="[CK-CONFIG] 刷新取 sfence_valid、satp/vsatp/hgatp changed 与 priv_virtChanged 之或",
        ),
        CoverPointDef(
            "config_pbmte",
            {"hPBMTE": Bin.values("hPBMTE"), "mPBMTE": Bin.values("mPBMTE")},
            description="[CK-CONFIG] 末级条目 PBMTE 按请求 s2xlate 选择",
        ),
        CoverPointDef(
            "config_s2x_save",
            {
                "saved_s2xlate": Bin.values("saved_s2xlate"),
                "saved_source": Bin.values("saved_source"),
            },
            description="[CK-CONFIG] 重查队列路径接受请求时携带非零 s2xlate 与来源",
        ),
        CoverPointDef(
            "flush_effect",
            {
                "gate_a": Bin.values("gate_a"),
                "clear_queue": Bin.values("clear_queue"),
                "clear_count": Bin.values("clear_count"),
            },
            description="[CK-CONFIG] 刷新通知触发的 A 门控、队列清空与计数清零",
        ),
    ),
    description="FC-CONFIG 配置复制（逐项配置输入变化、五源刷新取或、PBMTE 选择与请求翻译选择保存）",
    goal=100.0,
)


# ---------------------------------------------------------------------------
# FC-RESET：异步复位（CK-RESET）
# ---------------------------------------------------------------------------
RESET = CoverGroupDef(
    "l2tlb_reset",
    (
        CoverPointDef(
            "reset_clear",
            {
                "count_cleared": Bin.values("count_cleared"),
                "queue_cleared": Bin.values("queue_cleared"),
                "waiting_cleared": Bin.values("waiting_cleared"),
                "cancel_cleared": Bin.values("cancel_cleared"),
            },
            description="[CK-RESET] 异步复位清除入口计数、重查队列、等待位与取消标志",
        ),
        CoverPointDef(
            "reset_release",
            {
                "no_residual_resp": Bin.values("no_residual_resp"),
                "no_residual_a": Bin.values("no_residual_a"),
                "new_request_ok": Bin.values("new_request_ok"),
            },
            description="[CK-RESET] 复位释放后无残留有效响应/A 读且新请求可建立历史",
        ),
        CoverPointDef(
            "reset_wfi",
            {"wfi_delay_no_reset": Bin.values("wfi_delay_no_reset")},
            description="[CK-RESET] WFI 两个延迟寄存器无复位，复位期间可保持安全输出",
        ),
        CoverPointDef(
            "reset_comb_ready",
            {"comb_ready_not_txn": Bin.values("comb_ready_not_txn")},
            description="[CK-RESET] 复位期间观察到的组合 ready 不构成允许交易",
        ),
    ),
    description="FC-RESET 异步复位（清除范围、释放后初始状态与新请求历史、WFI 无复位、组合 ready）",
    goal=100.0,
)


# 辅助自检组（capture=False，不进入正式功能覆盖汇总）
COV_SELFTEST = CoverGroupDef(
    "l2tlb_cov_selftest",
    (
        CoverPointDef(
            "sampling_entry",
            {
                "admit": Bin.values("admit"),
                "lookup": Bin.values("lookup"),
                "queue": Bin.values("queue"),
                "read": Bin.values("read"),
                "track": Bin.values("track"),
                "retire": Bin.values("retire"),
                "credit": Bin.values("credit"),
                "flush": Bin.values("flush"),
                "wfi": Bin.values("wfi"),
                "config": Bin.values("config"),
                "reset": Bin.values("reset"),
            },
            description="覆盖采样入口自检：记录各 sample_* 入口被调用情况",
        ),
    ),
    description="L2TLB 覆盖模型辅助自检组（capture=False，不进入正式功能覆盖汇总）",
    goal=100.0,
)


FORMAL_GROUP_DEFINITIONS = {
    "admit": ADMIT,
    "lookup": LOOKUP,
    "queue": QUEUE,
    "read": READ,
    "track": TRACK,
    "retire": RETIRE,
    "credit": CREDIT,
    "flush": FLUSH,
    "wfi": WFI,
    "config": CONFIG,
    "reset": RESET,
}

CHECKPOINT_GROUPS = {
    "CK-HOLD": ("admit",),
    "CK-WAIT": ("admit",),
    "CK-ARB": ("lookup",),
    "CK-QUEUE": ("queue",),
    "CK-READ": ("read",),
    "CK-TRACK": ("track",),
    "CK-RETIRE": ("retire",),
    "CK-COUNT": ("credit",),
    "CK-SAFE": ("flush",),
    "CK-WFI": ("wfi",),
    "CK-CONFIG": ("config",),
    "CK-RESET": ("reset",),
}

SAMPLING_CONTRACT = {
    "admit": {
        "source": "DUT 实测 Q0/Q1 valid/ready 与载荷；队列状态取自独立端口模型重建的未结请求占用上界",
        "condition": "上升沿快照；q*_valid 才计接受/等待；Q1 valid&&!ready 才计等待长度、状态与 Q0 竞争",
        "comparison": "CK-HOLD/CK-WAIT 与 M-ADMIT-*/M-WAIT-* 的 ut_check 比较通过",
    },
    "lookup": {
        "source": "DUT 实测 Q0/Q1 接受、A 握手源号与 R0/R1 消费事件",
        "condition": "接受握手、A 握手与响应消费沿分别采样；预取来源与内部旁路标志无顶层导出，未列为正式分箱",
        "comparison": "CK-ARB 断言与 M-ARB-* 的 ut_check 比较通过",
    },
    "queue": {
        "source": "DUT 实测请求接受、A 握手、刷新输入与响应消费事件；占用由独立模型估计",
        "condition": "入队/出队/同拍/刷新/边界事件采样；满标志状态不可达不造命中",
        "comparison": "CK-QUEUE 断言与 M-QUEUE-* 的 ut_check 比较通过",
    },
    "read": {
        "source": "DUT 实测 A 握手地址/源号与 D 各 valid 拍 opcode/size/source/data",
        "condition": "A 握手沿采对齐/源号/仲裁/门控；双拍尾拍采来源与首尾拍间隔；单拍无间隙概念",
        "comparison": "CK-READ 断言与 M-READ-* 的 ut_check 比较通过",
    },
    "track": {
        "source": "DUT 实测 A 握手、D 尾拍、刷新输入与后续 A 可见后果",
        "condition": "A 置位、D 尾拍清位、刷新取消保持与刷新后旧读不回填的间接 A 行为；内部 refill_valid 无导出",
        "comparison": "CK-TRACK 断言与 M-TRACK-* 的 ut_check 比较通过",
    },
    "retire": {
        "source": "DUT 实测 R0 valid&&ready / R1 valid 消费事件与完整载荷快照",
        "condition": "逐拍状态与每个真实消费响应分别采样；期望字段由独立来源/结果模型比较",
        "comparison": "CK-RETIRE 断言与 M-RETIRE-* 的 ut_check 比较通过",
    },
    "credit": {
        "source": "由 DUT 实测 Q 接受与 R0/R1 消费事件重建的 6 位计数",
        "condition": "逐拍事件采样；旧值 40 仅在消费与准入受阻拍采样；故障/来源按每个消费结果采样",
        "comparison": "CK-COUNT 断言与 M-CREDIT-* 的 ut_check 比较通过",
    },
    "flush": {
        "source": "DUT 实测刷新输入、A 门控、D 尾拍接收、等待状态与后续读行为",
        "condition": "刷新生效窗口、D 尾拍沿与等待状态变化采样；回填抑制只取间接 A 后果",
        "comparison": "CK-SAFE 断言与 M-FLUSH-* 的 ut_check 比较通过",
    },
    "wfi": {
        "source": "DUT 实测 io_wfi_wfiReq/wfiSafe 逐沿与 A valid 门控",
        "condition": "复位历史建立后逐沿采样；请求/尾拍相位相关拍计入对应分箱",
        "comparison": "CK-WFI 断言与 M-WFI-* 的 ut_check 比较通过",
    },
    "config": {
        "source": "DUT 实测配置输入变化、刷新源输入、响应字段与 A 门控/清零后果",
        "condition": "逐项配置输入从默认值变化时采样；五源刷新输入上升沿采样；PBMTE 按消费请求 s2xlate 分类",
        "comparison": "CK-CONFIG 断言与 M-CONFIG-* 的 ut_check 比较通过",
    },
    "reset": {
        "source": "DUT 实测复位断言/释放后的 Q ready、R0/R1 valid、A valid 与 wfiSafe",
        "condition": "复位断言时按复位前有状态项采样清除分箱；释放后代次采样无残留与新请求建立",
        "comparison": "CK-RESET 断言与 M-RESET-* 的 ut_check 比较通过",
    },
}


def instantiate_formal_groups():
    """Instantiate one fresh formal CoverGroup per FC with capture=True."""
    return {
        key: definition.instantiate(f"l2tlb.{key}")
        for key, definition in FORMAL_GROUP_DEFINITIONS.items()
    }


def instantiate_selftest_group():
    """Create the auxiliary self-check group with capture disabled."""
    return COV_SELFTEST.instantiate("l2tlb.cov_selftest", capture=False)


def check_checkpoint_associations(required_checkpoints):
    """Mechanical bookkeeping check for planned CKs and declared coverage groups."""
    return [ck for ck in required_checkpoints if ck not in CHECKPOINT_GROUPS]


def sample_admit(
    group,
    *,
    q0_accept=INACTIVE,
    q1_accept=INACTIVE,
    priority=INACTIVE,
    wait_len=0,
    wait_state=INACTIVE,
    wait_compete=INACTIVE,
):
    group.sample(
        {
            "q0_accept": q0_accept,
            "q1_accept": q1_accept,
            "priority": priority,
            "wait_len": wait_len,
            "wait_state": wait_state,
            "wait_compete": wait_compete,
        }
    )


def sample_lookup(group, *, source=INACTIVE, route=INACTIVE, outcome=INACTIVE):
    group.sample(
        {
            "lookup_source": source,
            "lookup_route": route,
            "lookup_outcome": outcome,
        }
    )


def sample_queue(
    group,
    *,
    state=INACTIVE,
    op=INACTIVE,
    boundary=INACTIVE,
):
    group.sample(
        {
            "queue_state": state,
            "queue_op": op,
            "queue_boundary": boundary,
        }
    )


def sample_read(
    group,
    *,
    a_align=INACTIVE,
    read_source=INACTIVE,
    d_beats=INACTIVE,
    d_tail_source=INACTIVE,
    d_tail_gap=INACTIVE,
    read_arb=INACTIVE,
    read_gate=INACTIVE,
):
    group.sample(
        {
            "a_align": a_align,
            "read_source": read_source,
            "d_beats": d_beats,
            "d_tail_source": d_tail_source,
            "d_tail_gap": d_tail_gap,
            "read_arb": read_arb,
            "read_gate": read_gate,
        }
    )


def sample_track(
    group,
    *,
    track_event=INACTIVE,
    cancel_state=INACTIVE,
    track_source=INACTIVE,
):
    group.sample(
        {
            "track_event": track_event,
            "cancel_state": cancel_state,
            "track_source": track_source,
        }
    )


def sample_retire(
    group,
    *,
    r0_handshake=INACTIVE,
    r1_valid=INACTIVE,
    retire_source=INACTIVE,
    retire_fields=INACTIVE,
    retire_pbmte=INACTIVE,
    retire_port=INACTIVE,
):
    group.sample(
        {
            "r0_handshake": r0_handshake,
            "r1_valid": r1_valid,
            "retire_source": retire_source,
            "retire_fields": retire_fields,
            "retire_pbmte": retire_pbmte,
            "retire_port": retire_port,
        }
    )


def sample_credit(
    group,
    *,
    consume_width=INACTIVE,
    credit_event=INACTIVE,
    credit_old40=INACTIVE,
    credit_outcome=INACTIVE,
    credit_source=INACTIVE,
):
    group.sample(
        {
            "consume_width": consume_width,
            "credit_event": credit_event,
            "credit_old40": credit_old40,
            "credit_outcome": credit_outcome,
            "credit_source": credit_source,
        }
    )


def sample_flush(
    group,
    *,
    flush_gate=INACTIVE,
    flush_clear=INACTIVE,
    flush_drain=INACTIVE,
    safe_state=INACTIVE,
    safe_phase=INACTIVE,
):
    group.sample(
        {
            "flush_gate": flush_gate,
            "flush_clear": flush_clear,
            "flush_drain": flush_drain,
            "safe_state": safe_state,
            "safe_phase": safe_phase,
        }
    )


def sample_wfi(
    group,
    *,
    wfi_req=INACTIVE,
    wfi_delay=INACTIVE,
    wfi_last_tail=INACTIVE,
    wfi_deassert=INACTIVE,
    wfi_gate=INACTIVE,
):
    group.sample(
        {
            "wfi_req": wfi_req,
            "wfi_delay": wfi_delay,
            "wfi_last_tail": wfi_last_tail,
            "wfi_deassert": wfi_deassert,
            "wfi_gate": wfi_gate,
        }
    )


def sample_config(
    group,
    *,
    config_field=INACTIVE,
    flush_source=INACTIVE,
    config_pbmte=INACTIVE,
    config_s2x_save=INACTIVE,
    flush_effect=INACTIVE,
):
    group.sample(
        {
            "config_field": config_field,
            "flush_source": flush_source,
            "config_pbmte": config_pbmte,
            "config_s2x_save": config_s2x_save,
            "flush_effect": flush_effect,
        }
    )


def sample_reset(
    group,
    *,
    reset_clear=INACTIVE,
    reset_release=INACTIVE,
    reset_wfi=INACTIVE,
    reset_comb_ready=INACTIVE,
):
    group.sample(
        {
            "reset_clear": reset_clear,
            "reset_release": reset_release,
            "reset_wfi": reset_wfi,
            "reset_comb_ready": reset_comb_ready,
        }
    )


SAMPLERS = {
    "admit": sample_admit,
    "lookup": sample_lookup,
    "queue": sample_queue,
    "read": sample_read,
    "track": sample_track,
    "retire": sample_retire,
    "credit": sample_credit,
    "flush": sample_flush,
    "wfi": sample_wfi,
    "config": sample_config,
    "reset": sample_reset,
}
