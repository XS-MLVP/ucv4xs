"""Functional coverage model for UncacheEntry_1.

Formal groups keep capture=True (default) and are sampled only after the
independent comparison on the real DUT has passed.  Auxiliary self-check
groups use capture=False and never enter the formal functional JSON.

Each point/cross description starts with its associated checkpoint ID(s) from
ut_project/docs/spec/design/UncacheEntry_1.md.  CK-RESET-EXC-PENDING remains
an open gap and has no formal target; out-of-domain matrix rows are listed in
DISPOSITIONS and also have no formal target.
"""

from __future__ import annotations

from typing import Mapping

from toffee import Bin, CoverGroupDef, CoverPointDef, CrossDef

# ---------------------------------------------------------------------------
# Shared constants and key helpers
# ---------------------------------------------------------------------------
RESERVED_EXC_BITS = (23, 21, 15, 13, 7, 6, 4, 3)
MID_TARGET = 0x1


def resp_error_key(error: int, nderr: int) -> str:
    """Return the response error key used by the spec (error, nderr)."""
    return f"{int(bool(error))}{int(bool(nderr))}"


def reserved_exc_key(bits: Mapping[int, int] | int) -> int:
    """Compress the 8 reserved exception input bits into an 8-bit key.

    Key bit i maps to RESERVED_EXC_BITS[i].  A mapping keyed by exceptionVec
    index or the already compact integer is accepted.
    """
    if isinstance(bits, int):
        return bits & 0xFF
    key = 0
    for i, bit in enumerate(RESERVED_EXC_BITS):
        if bits.get(bit, 0):
            key |= 1 << i
    return key


# ---------------------------------------------------------------------------
# FG-RESET / FC-RESET : CK-RESET-STAGES
# ---------------------------------------------------------------------------
RESET_DEF = CoverGroupDef(
    "reset_observe",
    (
        CoverPointDef(
            "stage",
            {
                "idle": Bin.values("idle"),
                "wait_rob": Bin.values("wait_rob"),
                "req": Bin.values("req"),
                "resp": Bin.values("resp"),
                "wakeup": Bin.values("wakeup"),
                "wait": Bin.values("wait"),
            },
            description="[CK-RESET-STAGES] 复位断言前的事务前态（由公开阶段独立记录），观测主状态与有效输出清零",
        ),
        CoverPointDef(
            "exc_valid_after_reset",
            {"cleared": Bin.values("cleared")},
            description="[CK-RESET-STAGES] reset 保持至少一个 clock 上升沿后 io_exception_valid=0",
        ),
        CoverPointDef(
            "outputs_cleared",
            {"all_zero": Bin.values("all_zero")},
            description="[CK-RESET-STAGES] 复位断言/保持期 io_allocated、io_mmioSelect、io_slaveId_valid、wakeup/Out/req valid 全为 0",
        ),
    ),
    description="FG-RESET/FC-RESET：复位终止事务并可重用；观测 clock/reset 与公开有效输出",
)
RESET_GROUP = RESET_DEF.instantiate("UncacheEntry_1.reset")

# ---------------------------------------------------------------------------
# FG-ALLOC-ISSUE / FC-ALLOC : CK-ALLOC-REQ
# ---------------------------------------------------------------------------
ALLOC_REQUEST_DEF = CoverGroupDef(
    "alloc_request",
    (
        CoverPointDef(
            "req_type",
            {"mmio": Bin.values("mmio"), "nc": Bin.values("nc")},
            description="[CK-ALLOC-REQ] io_req_valid 保存后按 io_req_bits_mmio/nc 锁存类型并在有效输出阶段核对字段",
        ),
        CoverPointDef(
            "allocated_after_edge",
            {"allocated": Bin.values("allocated")},
            description="[CK-ALLOC-REQ] 请求保存边沿后 io_allocated=1",
        ),
        CoverPointDef(
            "same_cycle_issue",
            {"not_issued": Bin.values("not_issued")},
            description="[CK-ALLOC-REQ] 保存同拍未把新请求当作已发总线请求（io_uncache_req_valid=0）",
        ),
        CoverPointDef(
            "fields_match",
            {"match": Bin.values("match")},
            description="[CK-ALLOC-REQ] 后续有效输出阶段 robIdx/lqIdx/vaddr/paddr/fullva/gpaddr/mask/属性逐字段与输入记录比较通过",
        ),
    ),
    description="FG-ALLOC-ISSUE/FC-ALLOC：请求保存与类型锁存；观测 io_req_valid/io_req_bits_* 与 io_allocated",
)
ALLOC_REQUEST_GROUP = ALLOC_REQUEST_DEF.instantiate("UncacheEntry_1.alloc_request")

# ---------------------------------------------------------------------------
# FG-ALLOC-ISSUE / FC-ISSUE, FC-AGE : CK-ISSUE-NC, CK-ISSUE-MMIO, CK-AGE-ISSUE
# ---------------------------------------------------------------------------
ISSUE_NC_DEF = CoverGroupDef(
    "issue_nc",
    (
        CoverPointDef(
            "pending_relation",
            {"allowed": Bin.values("allowed"), "disallowed": Bin.values("disallowed")},
            description="[CK-ISSUE-NC] NC 保存时 io_rob_pendingPtr 与 robIdx 的年龄关系分类（含不许可类）",
        ),
        CoverPointDef(
            "issue_phase",
            {"next_cycle": Bin.values("next_cycle")},
            description="[CK-ISSUE-NC] NC 保存后下一拍 io_uncache_req_valid=1，不因 pendingPtr 延迟",
        ),
    ),
    (
        CrossDef(
            "pending_x_issue",
            ("pending_relation", "issue_phase"),
            description="[CK-ISSUE-NC] 许可/不许可 pendingPtr 下 NC 均在下一拍发起",
        ),
    ),
    description="FG-ALLOC-ISSUE/FC-ISSUE：NC 发起不等待 pendingPtr；观测 io_rob_pendingPtr_*、io_uncache_req_valid",
)
ISSUE_NC_GROUP = ISSUE_NC_DEF.instantiate("UncacheEntry_1.issue_nc")

_MMIO_RELATIONS = (
    "older",
    "equal",
    "later",
    "flag_wrap_159_160",
    "former_latter_allow",
    "former_latter_block",
)
ISSUE_MMIO_DEF = CoverGroupDef(
    "issue_mmio",
    (
        CoverPointDef(
            "relation",
            {k: Bin.values(k) for k in _MMIO_RELATIONS},
            description="[CK-ISSUE-MMIO, CK-AGE-ISSUE] MMIO robIdx 与寄存 pendingPtr 年龄关系类（older/equal/later、跨环、former/latter）",
        ),
        CoverPointDef(
            "outcome",
            {
                "allowed_entered_req": Bin.values("allowed_entered_req"),
                "blocked_stayed_idle": Bin.values("blocked_stayed_idle"),
            },
            description="[CK-ISSUE-MMIO, CK-AGE-ISSUE] 许可关系进入 s_req 并呈现 io_uncache_req_valid；不许可保持 s_idle 且 req_valid=0",
        ),
    ),
    (
        CrossDef(
            "relation_x_outcome",
            ("relation", "outcome"),
            include=(
                ("older", "allowed_entered_req"),
                ("equal", "allowed_entered_req"),
                ("flag_wrap_159_160", "allowed_entered_req"),
                ("former_latter_allow", "allowed_entered_req"),
                ("later", "blocked_stayed_idle"),
                ("former_latter_block", "blocked_stayed_idle"),
            ),
            description="[CK-ISSUE-MMIO, CK-AGE-ISSUE] 许可/不许可年龄类与发起结果成对一致",
        ),
    ),
    description="FG-ALLOC-ISSUE/FC-ISSUE, FC-AGE：MMIO 发起许可；观测 io_rob_pendingPtr_* 与 io_uncache_req_valid 首次有效拍",
)
ISSUE_MMIO_GROUP = ISSUE_MMIO_DEF.instantiate("UncacheEntry_1.issue_mmio")

ISSUE_MMIO_REGPHASE_DEF = CoverGroupDef(
    "issue_mmio_regphase",
    (
        CoverPointDef(
            "phase_evidence",
            {
                "input_change_same_cycle_ignored": Bin.values("input_change_same_cycle_ignored"),
                "input_change_next_cycle_effect": Bin.values("input_change_next_cycle_effect"),
                "reset_first_uses_zero": Bin.values("reset_first_uses_zero"),
            },
            description="[CK-ISSUE-MMIO, CK-AGE-ISSUE] pendingPtr 一级寄存相位：输入当拍不生效、下一拍生效；复位后首沿先使用寄存值 0",
        ),
    ),
    description="FG-ALLOC-ISSUE/FC-ISSUE, FC-AGE：pendingPtr 寄存相位；观测 io_rob_pendingPtr_* 变化前后与 io_uncache_req_valid",
)
ISSUE_MMIO_REGPHASE_GROUP = ISSUE_MMIO_REGPHASE_DEF.instantiate("UncacheEntry_1.issue_mmio_regphase")

# ---------------------------------------------------------------------------
# FG-ALLOC-ISSUE / FC-MMIOSEL : CK-MMIOSEL-LEVELS
# ---------------------------------------------------------------------------
MMIOSEL_DEF = CoverGroupDef(
    "mmiosel",
    (
        CoverPointDef(
            "stage_select",
            {
                "mmio_idle_0": Bin.values("mmio_idle_0"),
                "mmio_req_1": Bin.values("mmio_req_1"),
                "mmio_resp_1": Bin.values("mmio_resp_1"),
                "mmio_wakeup_1": Bin.values("mmio_wakeup_1"),
                "mmio_wait_1": Bin.values("mmio_wait_1"),
                "nc_idle_0": Bin.values("nc_idle_0"),
                "nc_req_0": Bin.values("nc_req_0"),
                "nc_resp_0": Bin.values("nc_resp_0"),
                "nc_wakeup_0": Bin.values("nc_wakeup_0"),
                "nc_wait_0": Bin.values("nc_wait_0"),
            },
            description="[CK-MMIOSEL-LEVELS] 各阶段实测 io_mmioSelect：MMIO 非空闲为 1、空闲为 0；NC 全阶段为 0",
        ),
    ),
    description="FG-ALLOC-ISSUE/FC-MMIOSEL：mmioSelect 阶段电平；观测 io_mmioSelect 与锁存类型/事务阶段",
)
MMIOSEL_GROUP = MMIOSEL_DEF.instantiate("UncacheEntry_1.mmiosel")

MMIOSEL_CONTRAST_DEF = CoverGroupDef(
    "mmiosel_contrast",
    (
        CoverPointDef(
            "contrast",
            {
                "mmio_select_without_req": Bin.values("mmio_select_without_req"),
                "nc_req_without_select": Bin.values("nc_req_without_select"),
            },
            description="[CK-MMIOSEL-LEVELS] io_mmioSelect 与 io_uncache_req_valid 不等价的可区分阶段（MMIO select=1 且 req=0；NC req=1 且 select=0）",
        ),
    ),
    description="FG-ALLOC-ISSUE/FC-MMIOSEL：select 与 req_valid 不等价对照",
)
MMIOSEL_CONTRAST_GROUP = MMIOSEL_CONTRAST_DEF.instantiate("UncacheEntry_1.mmiosel_contrast")

# ---------------------------------------------------------------------------
# FG-BUS-REQ / FC-REQ, FC-MASK : CK-REQ-HOLD, CK-REQ-CANCEL, CK-MASK-HALF
# ---------------------------------------------------------------------------
REQ_HOLD_DEF = CoverGroupDef(
    "req_hold",
    (
        CoverPointDef(
            "req_type",
            {"mmio": Bin.values("mmio"), "nc": Bin.values("nc")},
            description="[CK-REQ-HOLD] 总线请求类型（MMIO/NC）",
        ),
        CoverPointDef(
            "backpressure",
            {"zero": Bin.values("zero"), "short": Bin.values("short"), "long": Bin.values("long")},
            description="[CK-REQ-HOLD] io_uncache_req_ready=0 背压拍数分类（0/短/长），背压各拍 valid 与 payload 保持",
        ),
        CoverPointDef(
            "handshake",
            {"exactly_one": Bin.values("exactly_one")},
            description="[CK-REQ-HOLD] 每事务仅首个 valid&ready 上升沿握手一次，握手后不再重复请求",
        ),
        CoverPointDef(
            "fields_match",
            {"match": Bin.values("match")},
            description="[CK-REQ-HOLD] 握手沿 io_uncache_req_bits_* 与锁存请求 robIdx/addr/vaddr/mask/nc/memBackTypeMM 逐字段比较通过",
        ),
    ),
    (
        CrossDef(
            "type_x_backpressure",
            ("req_type", "backpressure"),
            description="[CK-REQ-HOLD] MMIO/NC 均在 0/短/长背压下完成一次握手并保持 payload",
        ),
    ),
    description="FG-BUS-REQ/FC-REQ：总线请求背压保持与单次握手；观测 io_uncache_req_valid/ready/bits_*",
)
REQ_HOLD_GROUP = REQ_HOLD_DEF.instantiate("UncacheEntry_1.req_hold")

REQ_CANCEL_DEF = CoverGroupDef(
    "req_cancel",
    (
        CoverPointDef(
            "evidence",
            {
                "ready0_suppressed": Bin.values("ready0_suppressed"),
                "ready1_suppressed": Bin.values("ready1_suppressed"),
                "released_no_handshake_no_old_output": Bin.values("released_no_handshake_no_old_output"),
                "retry_new_request_completed": Bin.values("retry_new_request_completed"),
            },
            description="[CK-REQ-CANCEL] s_req 匹配 needFlush 在 ready=0/1 同拍压制 io_uncache_req_valid 并释放，无握手/旧完成；取消后新请求可完成",
        ),
    ),
    description="FG-BUS-REQ/FC-REQ：请求阶段取消；观测 io_uncache_req_valid/ready、io_allocated 与后续新事务",
)
REQ_CANCEL_GROUP = REQ_CANCEL_DEF.instantiate("UncacheEntry_1.req_cancel")

MASK_DEF = CoverGroupDef(
    "mask",
    (
        CoverPointDef(
            "half",
            {"low": Bin.values("low"), "high": Bin.values("high")},
            description="[CK-MASK-HALF] paddr[3]=0 选输入 mask[7:0]（low），paddr[3]=1 选 mask[15:8]（high）",
        ),
        CoverPointDef(
            "pattern",
            {
                "single_bit": Bin.values("single_bit"),
                "multi_bit": Bin.values("multi_bit"),
                "complementary": Bin.values("complementary"),
                "distinct_halves": Bin.values("distinct_halves"),
            },
            description="[CK-MASK-HALF] 16 位输入 mask 可区分位型（单 bit/多 bit/互补/高低半区不同）",
        ),
        CoverPointDef(
            "addr3",
            {"addr3_0": Bin.values("addr3_0"), "addr3_1": Bin.values("addr3_1")},
            description="[CK-MASK-HALF] io_uncache_req_bits_addr[3] 与锁存 paddr[3] 一致",
        ),
    ),
    (
        CrossDef(
            "half_x_pattern",
            ("half", "pattern"),
            description="[CK-MASK-HALF] paddr[3]=0/1 与单/多/互补/高低半区不同位型逐位比较",
        ),
    ),
    description="FG-BUS-REQ/FC-MASK：mask half 选择；观测 io_uncache_req_bits_mask/addr[3] 与锁存 paddr/mask",
)
MASK_GROUP = MASK_DEF.instantiate("UncacheEntry_1.mask")

MASK_HOLD_DEF = CoverGroupDef(
    "mask_hold",
    (
        CoverPointDef(
            "hold",
            {"held_under_backpressure": Bin.values("held_under_backpressure")},
            description="[CK-MASK-HALF] 背压期间 io_uncache_req_bits_mask 保持不变",
        ),
    ),
    description="FG-BUS-REQ/FC-MASK：背压保持 mask",
)
MASK_HOLD_GROUP = MASK_HOLD_DEF.instantiate("UncacheEntry_1.mask_hold")

# ---------------------------------------------------------------------------
# FG-RESP-ID / FC-ID : CK-ID-BIND, CK-ID-REJECT
# ---------------------------------------------------------------------------
ID_BIND_DEF = CoverGroupDef(
    "id_bind",
    (
        CoverPointDef(
            "sid",
            {f"sid_{i}": Bin.values(i) for i in range(16)},
            description="[CK-ID-BIND] 完整 mid==7'h1 绑定后 io_slaveId_bits 逐位等于输入 sid（0~15 全值）",
        ),
        CoverPointDef(
            "phase",
            {
                "hit_cycle_old_value": Bin.values("hit_cycle_old_value"),
                "next_cycle_valid_new_value": Bin.values("next_cycle_valid_new_value"),
                "bound_at_handshake_cycle": Bin.values("bound_at_handshake_cycle"),
                "bound_after_handshake_cycle": Bin.values("bound_after_handshake_cycle"),
            },
            description="[CK-ID-BIND] 命中当拍 slaveId_valid 保持旧值、下一拍置位且 bits=sid；idResp 在总线握手当拍及之后到达的绑定相位",
        ),
    ),
    description="FG-RESP-ID/FC-ID：sid 绑定与相位；观测 io_uncache_idResp_*、io_uncache_req_valid、io_slaveId_valid/bits",
)
ID_BIND_GROUP = ID_BIND_DEF.instantiate("UncacheEntry_1.id_bind")

ID_LIFECYCLE_DEF = CoverGroupDef(
    "id_lifecycle",
    (
        CoverPointDef(
            "lifecycle",
            {
                "held_until_release": Bin.values("held_until_release"),
                "cleared_by_writeback": Bin.values("cleared_by_writeback"),
                "cleared_by_flush": Bin.values("cleared_by_flush"),
                "cleared_by_new_req": Bin.values("cleared_by_new_req"),
            },
            description="[CK-ID-BIND] io_slaveId_valid/bits 保持至释放；writeback/flush/新请求后 valid 清零",
        ),
    ),
    description="FG-RESP-ID/FC-ID：sid 生命周期保持与清除；观测 io_slaveId_valid/bits、消费/取消/新请求事件",
)
ID_LIFECYCLE_GROUP = ID_LIFECYCLE_DEF.instantiate("UncacheEntry_1.id_lifecycle")

_REJECT_MIDS = tuple(m for m in range(128) if m != MID_TARGET)
ID_REJECT_DEF = CoverGroupDef(
    "id_reject",
    (
        CoverPointDef(
            "mid",
            {f"mid_{m:02x}": Bin.values(m) for m in _REJECT_MIDS},
            description="[CK-ID-REJECT] 非 7'h1 的完整 7 位 mid（含高位别名 0x11/0x21/0x41/0x81 与全 0/全 1）",
        ),
        CoverPointDef(
            "req_valid_state",
            {"req_valid_0": Bin.values(0), "req_valid_1": Bin.values(1)},
            description="[CK-ID-REJECT] idResp 广播时的 req_valid 状态（0/1）",
        ),
        CoverPointDef(
            "rejected",
            {"no_change": Bin.values("no_change")},
            description="[CK-ID-REJECT] 错误 mid 或 req_valid=0 时 slaveAccept/slaveId 与事务状态不变",
        ),
    ),
    (
        CrossDef(
            "mid_x_req_valid",
            ("mid", "req_valid_state"),
            max_auto_bins=256,
            description="[CK-ID-REJECT] 127 个非 1 mid 在 req_valid=1 与 0 下均被拒绝",
        ),
    ),
    description="FG-RESP-ID/FC-ID：idResp mid 拒绝；观测 io_uncache_idResp_valid/bits_mid/sid 与 io_slaveId_valid/bits",
)
ID_REJECT_GROUP = ID_REJECT_DEF.instantiate("UncacheEntry_1.id_reject")

ID_REJECT_FOLLOW_DEF = CoverGroupDef(
    "id_reject_follow",
    (
        CoverPointDef(
            "follow",
            {"legal_bind_after_reject": Bin.values("legal_bind_after_reject")},
            description="[CK-ID-REJECT] 拒绝错误 mid 后合法 7'h1 仍可正常绑定",
        ),
    ),
    description="FG-RESP-ID/FC-ID：拒绝后合法绑定对照",
)
ID_REJECT_FOLLOW_GROUP = ID_REJECT_FOLLOW_DEF.instantiate("UncacheEntry_1.id_reject_follow")

# ---------------------------------------------------------------------------
# FG-RESP-ID / FC-RESP : CK-RESP-SAVE
# ---------------------------------------------------------------------------
_RESP_ERR_BINS = {k: Bin.values(k) for k in ("00", "01", "10", "11")}
RESP_DEF = CoverGroupDef(
    "resp",
    (
        CoverPointDef(
            "req_type",
            {"mmio": Bin.values("mmio"), "nc": Bin.values("nc")},
            description="[CK-RESP-SAVE] 响应所属事务类型（MMIO/NC）",
        ),
        CoverPointDef(
            "err_comb",
            _RESP_ERR_BINS,
            description="[CK-RESP-SAVE] error/nderr 四种组合（00/01/10/11）保存并映射 exceptionVec_5=nderr/_19=derr",
        ),
        CoverPointDef(
            "data_pattern",
            {
                "zero": Bin.values("zero"),
                "all_ones": Bin.values("all_ones"),
                "alt_a": Bin.values("alt_a"),
                "alt_5": Bin.values("alt_5"),
                "high_low_diff": Bin.values("high_low_diff"),
                "walking_one": Bin.values("walking_one"),
            },
            description="[CK-RESP-SAVE] 64 位 response data 模式（全 0/全 1/0xAA../0x55../高低 32 位不同/走 1）保存并在有效 Out 输出逐位一致",
        ),
        CoverPointDef(
            "delay",
            {"immediate": Bin.values("immediate"), "delayed_1": Bin.values("delayed_1"), "delayed_multi": Bin.values("delayed_multi")},
            description="[CK-RESP-SAVE] 总线握手后 response 到达延迟分类（立即/延迟 1 拍/多拍）",
        ),
        CoverPointDef(
            "cancel_kind",
            {
                "no_cancel_control": Bin.values("no_cancel_control"),
                "current_needflush": Bin.values("current_needflush"),
                "sticky_needflushreg": Bin.values("sticky_needflushreg"),
            },
            description="[CK-RESP-SAVE] response 到达时的取消上下文（无取消对照/当前 needFlush/寄存 needFlushReg）",
        ),
        CoverPointDef(
            "cancel_result",
            {"entered_wakeup": Bin.values("entered_wakeup"), "flushed_no_out": Bin.values("flushed_no_out")},
            description="[CK-RESP-SAVE] 无取消 response 进入 wakeup；取消挂起 response 同拍 flush 且无 wakeup/Out",
        ),
    ),
    (
        CrossDef(
            "type_x_err",
            ("req_type", "err_comb"),
            description="[CK-RESP-SAVE] MMIO 与 NC 各覆盖 00/01/10/11 四种响应错误组合",
        ),
    ),
    description="FG-RESP-ID/FC-RESP：响应保存与取消挂起；观测 io_uncache_resp_valid/bits_data/error/nderr、io_allocated 与后续输出",
)
RESP_GROUP = RESP_DEF.instantiate("UncacheEntry_1.resp")

RESP_DATA_WALK_DEF = CoverGroupDef(
    "resp_data_walk",
    (
        CoverPointDef(
            "bit_index",
            {f"bit_{i}": Bin.values(i) for i in range(64)},
            description="[CK-RESP-SAVE, CK-OUT-DATA] 64 位 response data 逐 bit 走 1 保存并在有效 Out 输出逐位比较",
        ),
    ),
    description="FG-RESP-ID/FC-RESP, FG-OUTPUT-EXC/FC-OUT：64 位 data 逐位接线覆盖",
)
RESP_DATA_WALK_GROUP = RESP_DATA_WALK_DEF.instantiate("UncacheEntry_1.resp_data_walk")

# ---------------------------------------------------------------------------
# FG-WAKEUP / FC-WAKE : CK-WAKE-SELECT, CK-WAKE-CANCEL
# ---------------------------------------------------------------------------
WAKE_DEF = CoverGroupDef(
    "wake",
    (
        CoverPointDef(
            "req_type",
            {"mmio": Bin.values("mmio"), "nc": Bin.values("nc")},
            description="[CK-WAKE-SELECT] 锁存事务类型决定唯一有效 wakeup 通道",
        ),
        CoverPointDef(
            "backpressure",
            {
                "ready0_hold": Bin.values("ready0_hold"),
                "ready1_handshake": Bin.values("ready1_handshake"),
                "mismatch_ready_toggled": Bin.values("mismatch_ready_toggled"),
            },
            description="[CK-WAKE-SELECT] 对应 ready=0 保持 valid/bits、ready=1 握手一次；非匹配 ready 翻转无副作用",
        ),
        CoverPointDef(
            "lqidx_value",
            {"zero": Bin.values(0), "one": Bin.values(1), "max_118": Bin.values(118), "max_119": Bin.values(119)},
            description="[CK-WAKE-SELECT] wakeup bits lqIdx value 边界 0/1/118/119 与输入记录一致",
        ),
        CoverPointDef(
            "lqidx_flag",
            {"flag_0": Bin.values(0), "flag_1": Bin.values(1)},
            description="[CK-WAKE-SELECT] wakeup bits lqIdx flag 0/1 与输入记录一致",
        ),
    ),
    (
        CrossDef(
            "type_x_backpressure",
            ("req_type", "backpressure"),
            description="[CK-WAKE-SELECT] MMIO/NC 在对应背压、释放与非匹配 ready 翻转下均正确",
        ),
    ),
    description="FG-WAKEUP/FC-WAKE：wakeup 类型选择与背压；观测 io_mmioWakeup_*/io_ncWakeup_* 与 ready",
)
WAKE_GROUP = WAKE_DEF.instantiate("UncacheEntry_1.wake")

WAKE_ORDER_DEF = CoverGroupDef(
    "wake_order",
    (
        CoverPointDef(
            "order",
            {"wakeup_handshake_before_out": Bin.values("wakeup_handshake_before_out")},
            description="[CK-WAKE-SELECT] 匹配 ready 握手一次后才进入 s_wait 并首次出现对应 Out（先 wakeup 后 Out）",
        ),
    ),
    description="FG-WAKEUP/FC-WAKE：wakeup 与 Out 先后顺序",
)
WAKE_ORDER_GROUP = WAKE_ORDER_DEF.instantiate("UncacheEntry_1.wake_order")

WAKE_CANCEL_DEF = CoverGroupDef(
    "wake_cancel",
    (
        CoverPointDef(
            "cancel_phase",
            {
                "current_needflush_only": Bin.values("current_needflush_only"),
                "reg_needflushreg": Bin.values("reg_needflushreg"),
                "sticky_withdrawn": Bin.values("sticky_withdrawn"),
            },
            description="[CK-WAKE-CANCEL] 当前 needFlush-only、寄存 needFlushReg、redirect 撤回后的粘滞取消三种条件",
        ),
        CoverPointDef(
            "ready",
            {"ready0": Bin.values(0), "ready1": Bin.values(1)},
            description="[CK-WAKE-CANCEL] 对应 wakeup ready=0/1 相位",
        ),
        CoverPointDef(
            "result",
            {
                "wakeup_masked_or_handshake_then_flush": Bin.values("wakeup_masked_or_handshake_then_flush"),
                "no_out_after_cancel": Bin.values("no_out_after_cancel"),
            },
            description="[CK-WAKE-CANCEL] needFlushReg 屏蔽 wakeup valid；仅当前 needFlush 同拍可见/握手后 flush；取消后无后续 Out",
        ),
    ),
    (
        CrossDef(
            "phase_x_ready",
            ("cancel_phase", "ready"),
            description="[CK-WAKE-CANCEL] 三种取消条件 × ready=0/1 实际观察并比较",
        ),
    ),
    description="FG-WAKEUP/FC-WAKE：wakeup 阶段取消相位；观测 io_mmioWakeup_*/io_ncWakeup_*、io_redirect_*、io_allocated 与后续 Out",
)
WAKE_CANCEL_GROUP = WAKE_CANCEL_DEF.instantiate("UncacheEntry_1.wake_cancel")

# ---------------------------------------------------------------------------
# FG-OUTPUT-EXC / FC-OUT, FC-EXCEPTION : CK-OUT-DATA, CK-OUT-CANCEL, CK-EXCEPTION-PAYLOAD
# ---------------------------------------------------------------------------
OUT_DEF = CoverGroupDef(
    "out",
    (
        CoverPointDef(
            "req_type",
            {"mmio": Bin.values("mmio"), "nc": Bin.values("nc")},
            description="[CK-OUT-DATA] 锁存类型决定唯一有效 Out 通道",
        ),
        CoverPointDef(
            "err_comb",
            _RESP_ERR_BINS,
            description="[CK-OUT-DATA] Out 有效阶段 exceptionVec_5=nderr/_19=derr 四组合与响应记录一致",
        ),
        CoverPointDef(
            "backpressure",
            {
                "short_backpressure": Bin.values("short_backpressure"),
                "long_backpressure": Bin.values("long_backpressure"),
                "mismatch_ready_only": Bin.values("mismatch_ready_only"),
            },
            description="[CK-OUT-DATA] 对应 ready 短/长背压保持 payload；仅非选择通道 ready 变化不消费",
        ),
        CoverPointDef(
            "lqidx_value",
            {"zero": Bin.values(0), "one": Bin.values(1), "max_118": Bin.values(118), "max_119": Bin.values(119)},
            description="[CK-OUT-DATA] Out lqIdx value 边界 0/1/118/119 与请求记录一致",
        ),
        CoverPointDef(
            "lqidx_flag",
            {"flag_0": Bin.values(0), "flag_1": Bin.values(1)},
            description="[CK-OUT-DATA] Out lqIdx flag 0/1 与请求记录一致",
        ),
        CoverPointDef(
            "payload_match",
            {"match": Bin.values("match")},
            description="[CK-OUT-DATA] Out 有效阶段 data/paddr/lqIdx 与独立请求/响应记录逐字段比较通过",
        ),
        CoverPointDef(
            "release",
            {"released_once": Bin.values("released_once")},
            description="[CK-OUT-DATA] 匹配 valid&ready 消费一次并释放（下一拍 io_allocated=0、io_slaveId_valid=0、无重复 Out 且触发下一拍 exception）",
        ),
    ),
    (
        CrossDef(
            "type_x_err",
            ("req_type", "err_comb"),
            description="[CK-OUT-DATA] MMIO 与 NC Out 均覆盖 00/01/10/11 响应错误组合",
        ),
        CrossDef(
            "type_x_backpressure",
            ("req_type", "backpressure"),
            description="[CK-OUT-DATA] MMIO 与 NC 均覆盖背压与非匹配 ready 对照",
        ),
    ),
    description="FG-OUTPUT-EXC/FC-OUT：Out 数据/身份/错误与消费释放；观测 io_mmioOut_*/io_mmioRawData_lqData/io_ncOut_* 与 ready",
)
OUT_GROUP = OUT_DEF.instantiate("UncacheEntry_1.out")

OUT_CANCEL_DEF = CoverGroupDef(
    "out_cancel",
    (
        CoverPointDef(
            "req_type",
            {"mmio": Bin.values("mmio"), "nc": Bin.values("nc")},
            description="[CK-OUT-CANCEL] 事务类型（MMIO/NC）",
        ),
        CoverPointDef(
            "cancel_ready",
            {
                "redirect_ready0": Bin.values("redirect_ready0"),
                "redirect_ready1": Bin.values("redirect_ready1"),
                "no_redirect_control": Bin.values("no_redirect_control"),
            },
            description="[CK-OUT-CANCEL] s_wait 中 redirect 与对应 ready=0/1 同拍及无 redirect 对照",
        ),
        CoverPointDef(
            "result",
            {
                "valid_kept": Bin.values("valid_kept"),
                "flushed_no_exc": Bin.values("flushed_no_exc"),
                "consumed_with_exc": Bin.values("consumed_with_exc"),
            },
            description="[CK-OUT-CANCEL] 当前 needFlush 不屏蔽 Out.valid；ready=0 释放无异常；ready=1 同拍消费并产生下一拍 exception",
        ),
    ),
    (
        CrossDef(
            "type_x_cancel_ready",
            ("req_type", "cancel_ready"),
            description="[CK-OUT-CANCEL] 两类型 × ready=0/1 × redirect/无 redirect 对照",
        ),
    ),
    description="FG-OUTPUT-EXC/FC-OUT：消费阶段取消边界；观测 Out valid/ready、io_redirect_*、io_allocated 与下一拍 exception",
)
OUT_CANCEL_GROUP = OUT_CANCEL_DEF.instantiate("UncacheEntry_1.out_cancel")

EXCEPTION_DEF = CoverGroupDef(
    "exception",
    (
        CoverPointDef(
            "err_comb",
            _RESP_ERR_BINS,
            description="[CK-EXCEPTION-PAYLOAD] 四种响应错误组合映射 exceptionVec_5=nderr/_19=derr，无错误 00 也报告",
        ),
        CoverPointDef(
            "reserved_bits",
            {
                "zero": Bin.values(0),
                "all_ones": Bin.values(0xFF),
                **{f"bit_{i}": Bin.values(1 << i) for i in range(8)},
                "pair_01": Bin.values(0x03),
                "pair_23": Bin.values(0x0C),
                "pair_45": Bin.values(0x30),
                "pair_67": Bin.values(0xC0),
            },
            description="[CK-ALLOC-REQ, CK-EXCEPTION-PAYLOAD] 8 个保留输入异常位（23/21/15/13/7/6/4/3）在消费后 io_exception_bits 逐位原值透传",
        ),
        CoverPointDef(
            "rob_idx_checked",
            {"match": Bin.values("match")},
            description="[CK-EXCEPTION-PAYLOAD] io_exception_bits_robIdx flag/value/isFormer 与原请求一致",
        ),
        CoverPointDef(
            "fullva_checked",
            {"match": Bin.values("match")},
            description="[CK-EXCEPTION-PAYLOAD] io_exception_bits_fullva 64 位与原请求一致",
        ),
        CoverPointDef(
            "gpaddr_checked",
            {"match": Bin.values("match")},
            description="[CK-EXCEPTION-PAYLOAD] io_exception_bits_gpaddr 64 位与原请求一致",
        ),
        CoverPointDef(
            "is_hyper_checked",
            {"match": Bin.values("match")},
            description="[CK-EXCEPTION-PAYLOAD] io_exception_bits_isHyper 与原请求一致",
        ),
        CoverPointDef(
            "is_vs_nonleaf_checked",
            {"match": Bin.values("match")},
            description="[CK-EXCEPTION-PAYLOAD] io_exception_bits_isForVSnonLeafPTE 与原请求一致",
        ),
    ),
    description="FG-OUTPUT-EXC/FC-EXCEPTION, FG-ALLOC-ISSUE/FC-ALLOC：消费后一拍异常元信息；观测 io_exception_valid/bits_*",
)
EXCEPTION_GROUP = EXCEPTION_DEF.instantiate("UncacheEntry_1.exception")

EXCEPTION_TIMING_DEF = CoverGroupDef(
    "exception_timing",
    (
        CoverPointDef(
            "timing",
            {
                "one_cycle": Bin.values("one_cycle"),
                "cleared_next": Bin.values("cleared_next"),
                "consecutive_two": Bin.values("consecutive_two"),
            },
            description="[CK-EXCEPTION-PAYLOAD] 写回后一拍 io_exception_valid=1 恰一拍；无新消费下一拍回 0；连续消费分别产生对应异常",
        ),
    ),
    description="FG-OUTPUT-EXC/FC-EXCEPTION：异常 valid 时序；观测 io_exception_valid 与 writeback 消费边沿",
)
EXCEPTION_TIMING_GROUP = EXCEPTION_TIMING_DEF.instantiate("UncacheEntry_1.exception_timing")

# ---------------------------------------------------------------------------
# FG-CANCEL / FC-FLUSH, FC-AGE : CK-FLUSH-*, CK-AGE-CANCEL
# ---------------------------------------------------------------------------
FLUSH_EARLY_DEF = CoverGroupDef(
    "flush_early",
    (
        CoverPointDef(
            "evidence",
            {
                "wait_rob_released": Bin.values("wait_rob_released"),
                "req_ready0_suppressed_released": Bin.values("req_ready0_suppressed_released"),
                "req_ready1_suppressed_released": Bin.values("req_ready1_suppressed_released"),
                "retry_new_request_completed": Bin.values("retry_new_request_completed"),
            },
            description="[CK-FLUSH-EARLY] s_idle/wait ROB 与 s_req(ready=0/1) 匹配 redirect 立即释放且无总线副作用；取消后新事务可完成",
        ),
    ),
    description="FG-CANCEL/FC-FLUSH：提前取消；观测 io_redirect_*、io_allocated、io_uncache_req_valid 与后续新事务",
)
FLUSH_EARLY_GROUP = FLUSH_EARLY_DEF.instantiate("UncacheEntry_1.flush_early")

FLUSH_RESP_DEF = CoverGroupDef(
    "flush_resp",
    (
        CoverPointDef(
            "evidence",
            {
                "redirect_latched_not_released": Bin.values("redirect_latched_not_released"),
                "withdrawn_still_sticky": Bin.values("withdrawn_still_sticky"),
                "response_flushed_no_wakeup": Bin.values("response_flushed_no_wakeup"),
                "control_entered_wakeup": Bin.values("control_entered_wakeup"),
            },
            description="[CK-FLUSH-RESP-STICKY] s_resp 匹配 redirect 仅锁存 needFlushReg 不提前释放、撤回后仍粘滞；response 到达同拍 flush 无 wakeup/Out；无取消对照进入 wakeup",
        ),
    ),
    description="FG-CANCEL/FC-FLUSH：响应等待阶段粘滞取消；观测 io_allocated、io_redirect_*、io_uncache_resp_valid 与后续 wakeup/Out",
)
FLUSH_RESP_GROUP = FLUSH_RESP_DEF.instantiate("UncacheEntry_1.flush_resp")

FLUSH_WAKE_OUT_DEF = CoverGroupDef(
    "flush_wake_out",
    (
        CoverPointDef(
            "stage_ready",
            {
                "wakeup_ready0": Bin.values("wakeup_ready0"),
                "wakeup_ready1": Bin.values("wakeup_ready1"),
                "wait_ready0": Bin.values("wait_ready0"),
                "wait_ready1": Bin.values("wait_ready1"),
            },
            description="[CK-FLUSH-WAKE-OUT] s_wakeup/s_wait 与对应 ready=0/1 边界",
        ),
        CoverPointDef(
            "req_type",
            {"mmio": Bin.values("mmio"), "nc": Bin.values("nc")},
            description="[CK-FLUSH-WAKE-OUT] 事务类型（MMIO/NC）",
        ),
        CoverPointDef(
            "result",
            {
                "wakeup_cancel_no_out": Bin.values("wakeup_cancel_no_out"),
                "wait_cancel_no_exc": Bin.values("wait_cancel_no_exc"),
                "wait_consume_with_exc": Bin.values("wait_consume_with_exc"),
                "reuse_completed": Bin.values("reuse_completed"),
            },
            description="[CK-FLUSH-WAKE-OUT] wakeup 取消后无 Out；s_wait ready=0 释放无异常；ready=1 同拍消费有异常；取消后可重用",
        ),
    ),
    (
        CrossDef(
            "stage_ready_x_type",
            ("stage_ready", "req_type"),
            description="[CK-FLUSH-WAKE-OUT] MMIO/NC 在 wakeup/wait × ready=0/1 取消边界均实际观察",
        ),
    ),
    description="FG-CANCEL/FC-FLUSH：wakeup/消费阶段取消；观测各阶段 valid、ready、io_allocated、io_slaveId_valid 与下一拍 exception",
)
FLUSH_WAKE_OUT_GROUP = FLUSH_WAKE_OUT_DEF.instantiate("UncacheEntry_1.flush_wake_out")

_AGE_RELATIONS = (
    "same_flag_newer_cancel",
    "same_flag_older_survive",
    "equal_level0_survive",
    "equal_level1_cancel",
    "flag_wrap_cancel",
    "flag_wrap_survive",
    "former_latter_cancel",
    "latter_former_survive",
)
AGE_CANCEL_DEF = CoverGroupDef(
    "age_cancel",
    (
        CoverPointDef(
            "relation",
            {k: Bin.values(k) for k in _AGE_RELATIONS},
            description="[CK-AGE-CANCEL] 独立 ROB 年龄模型分类（同 flag 较新/较老/相等、level=0/1、159->160 跨环、former/latter 方向）",
        ),
        CoverPointDef(
            "outcome",
            {"cancelled": Bin.values("cancelled"), "survived": Bin.values("survived")},
            description="[CK-AGE-CANCEL] 匹配年龄 redirect 按阶段取消；较老/无效/不匹配 redirect 不取消且事务完成至 wakeup/Out/exception",
        ),
    ),
    (
        CrossDef(
            "relation_x_outcome",
            ("relation", "outcome"),
            include=(
                ("same_flag_newer_cancel", "cancelled"),
                ("same_flag_older_survive", "survived"),
                ("equal_level0_survive", "survived"),
                ("equal_level1_cancel", "cancelled"),
                ("flag_wrap_cancel", "cancelled"),
                ("flag_wrap_survive", "survived"),
                ("former_latter_cancel", "cancelled"),
                ("latter_former_survive", "survived"),
            ),
            description="[CK-AGE-CANCEL] 匹配/较老/level/former-latter 关系与取消/幸存结果成对一致",
        ),
    ),
    description="FG-CANCEL/FC-AGE：redirect 年龄匹配与取消；观测 io_redirect_*、io_allocated、各阶段 valid 与后续完成",
)
AGE_CANCEL_GROUP = AGE_CANCEL_DEF.instantiate("UncacheEntry_1.age_cancel")

AGE_CANCEL_SAMECYCLE_DEF = CoverGroupDef(
    "age_cancel_samecycle",
    (
        CoverPointDef(
            "evidence",
            {"new_request_not_cancelled": Bin.values("new_request_not_cancelled")},
            description="[CK-AGE-CANCEL] redirect 与 io_req_valid 同拍时按 req_valid 旧值不取消新保存请求",
        ),
    ),
    description="FG-CANCEL/FC-AGE：同拍 req/redirect 边界",
)
AGE_CANCEL_SAMECYCLE_GROUP = AGE_CANCEL_SAMECYCLE_DEF.instantiate("UncacheEntry_1.age_cancel_samecycle")

# ---------------------------------------------------------------------------
# FG-REUSE / FC-REUSE : CK-REUSE-CYCLE
# ---------------------------------------------------------------------------
REUSE_DEF = CoverGroupDef(
    "reuse",
    (
        CoverPointDef(
            "release_kind",
            {"normal_consume": Bin.values("normal_consume"), "cancel_release": Bin.values("cancel_release")},
            description="[CK-REUSE-CYCLE] 前一轮释放方式（正常消费/取消释放）",
        ),
        CoverPointDef(
            "type_transition",
            {
                "mmio_to_mmio": Bin.values("mmio_to_mmio"),
                "nc_to_nc": Bin.values("nc_to_nc"),
                "mmio_to_nc": Bin.values("mmio_to_nc"),
                "nc_to_mmio": Bin.values("nc_to_mmio"),
            },
            description="[CK-REUSE-CYCLE] 前后轮类型组合（MMIO<->NC 交替与同类型）",
        ),
        CoverPointDef(
            "rounds",
            {"single_reuse": Bin.values("single_reuse"), "multi_round": Bin.values("multi_round")},
            description="[CK-REUSE-CYCLE] 重用轮次（单次/连续多轮）",
        ),
        CoverPointDef(
            "no_leak",
            {
                "old_sid_not_leaked": Bin.values("old_sid_not_leaked"),
                "old_error_not_leaked": Bin.values("old_error_not_leaked"),
                "old_data_not_leaked": Bin.values("old_data_not_leaked"),
                "old_exc_not_repeated": Bin.values("old_exc_not_repeated"),
            },
            description="[CK-REUSE-CYCLE] 新事务不继承旧 sid/error/data/异常，旧值不重复报告",
        ),
        CoverPointDef(
            "sid_restart",
            {"slaveid_valid_restarts_zero": Bin.values("slaveid_valid_restarts_zero")},
            description="[CK-REUSE-CYCLE] 重用后 io_slaveId_valid 从 0 重新开始，仅新合法绑定更新 sid",
        ),
    ),
    (
        CrossDef(
            "release_x_transition",
            ("release_kind", "type_transition"),
            description="[CK-REUSE-CYCLE] 正常/取消释放 × MMIO/NC 四种类型转换均完整比较",
        ),
    ),
    description="FG-REUSE/FC-REUSE：释放后重用；观测新事务全周期公开输出与旧事务回执对比",
)
REUSE_GROUP = REUSE_DEF.instantiate("UncacheEntry_1.reuse")

# ---------------------------------------------------------------------------
# FG-IDLE / FC-IDLE : CK-IDLE-STABLE
# ---------------------------------------------------------------------------
IDLE_DEF = CoverGroupDef(
    "idle",
    (
        CoverPointDef(
            "evidence",
            {
                "idle_all_valid_zero": Bin.values("idle_all_valid_zero"),
                "disabled_req_payload_toggle": Bin.values("disabled_req_payload_toggle"),
                "disabled_idresp_payload_toggle": Bin.values("disabled_idresp_payload_toggle"),
                "disabled_resp_payload_toggle": Bin.values("disabled_resp_payload_toggle"),
                "disabled_redirect_payload_toggle": Bin.values("disabled_redirect_payload_toggle"),
                "nonselect_ready_nc_during_mmio": Bin.values("nonselect_ready_nc_during_mmio"),
                "nonselect_ready_mmio_during_nc": Bin.values("nonselect_ready_mmio_during_nc"),
                "nonselect_ready_mismatch_wakeup": Bin.values("nonselect_ready_mismatch_wakeup"),
                "valid_input_control_observed": Bin.values("valid_input_control_observed"),
            },
            description="[CK-IDLE-STABLE] 空闲多拍 valid 全 0、禁用输入 payload 翻转无副作用、非选择 ready 不推进、有效输入对照可区分",
        ),
    ),
    description="FG-IDLE/FC-IDLE：空闲与禁用输入稳定；观测各有效输出与翻转前后状态/输出快照",
)
IDLE_GROUP = IDLE_DEF.instantiate("UncacheEntry_1.idle")

# ---------------------------------------------------------------------------
# Formal group registry
# ---------------------------------------------------------------------------
FORMAL_GROUPS = (
    RESET_GROUP,
    ALLOC_REQUEST_GROUP,
    ISSUE_NC_GROUP,
    ISSUE_MMIO_GROUP,
    ISSUE_MMIO_REGPHASE_GROUP,
    MMIOSEL_GROUP,
    MMIOSEL_CONTRAST_GROUP,
    REQ_HOLD_GROUP,
    REQ_CANCEL_GROUP,
    MASK_GROUP,
    MASK_HOLD_GROUP,
    ID_BIND_GROUP,
    ID_LIFECYCLE_GROUP,
    ID_REJECT_GROUP,
    ID_REJECT_FOLLOW_GROUP,
    RESP_GROUP,
    RESP_DATA_WALK_GROUP,
    WAKE_GROUP,
    WAKE_ORDER_GROUP,
    WAKE_CANCEL_GROUP,
    OUT_GROUP,
    OUT_CANCEL_GROUP,
    EXCEPTION_GROUP,
    EXCEPTION_TIMING_GROUP,
    FLUSH_EARLY_GROUP,
    FLUSH_RESP_GROUP,
    FLUSH_WAKE_OUT_GROUP,
    AGE_CANCEL_GROUP,
    AGE_CANCEL_SAMECYCLE_GROUP,
    REUSE_GROUP,
    IDLE_GROUP,
)


def formal_groups():
    """Return all formal CoverGroup instances (capture=True)."""
    return FORMAL_GROUPS


# ---------------------------------------------------------------------------
# Auxiliary groups (capture=False) for local self-check / characterization
# ---------------------------------------------------------------------------
RESET_EXC_AUX_DEF = CoverGroupDef(
    "reset_exc_aux",
    (
        CoverPointDef(
            "snapshot",
            {
                "asserted": Bin.values("asserted"),
                "held": Bin.values("held"),
                "released_first_cycle": Bin.values("released_first_cycle"),
            },
            description="辅助实测记录：复位断言/保持/释放首拍异常输出；CK-RESET-EXC-PENDING 保持 open/gap，非正式覆盖",
        ),
    ),
    description="辅助自检/特征化：复位后异常输出实测，不进入正式功能覆盖 JSON",
)
SELFTEST_AUX_DEF = CoverGroupDef(
    "selftest_aux",
    (
        CoverPointDef(
            "check_result",
            {"pass": Bin.values("pass"), "detected": Bin.values("detected")},
            description="辅助自检：本地比较器/覆盖采样路径自检，不进入正式功能覆盖 JSON",
        ),
    ),
    description="辅助自检：本地断言与覆盖隔离检查",
)


def make_reset_exc_aux(instance: str = "aux.reset_exc") -> object:
    """Create an isolated capture=False characterization group."""
    return RESET_EXC_AUX_DEF.instantiate(instance, capture=False)


def make_selftest_aux(instance: str = "aux.selftest") -> object:
    """Create an isolated capture=False self-check group."""
    return SELFTEST_AUX_DEF.instantiate(instance, capture=False)


# ---------------------------------------------------------------------------
# Sampling interface (transaction/observed-attribute sampling)
# ---------------------------------------------------------------------------
def _record(group, payload, matched=True):
    """Sample a formal group only when the independent check passed."""
    if not matched:
        return None
    return group.sample(payload, details=False)


def sample_reset(stage, exc_valid_after_reset="cleared", outputs_cleared="all_zero", matched=True):
    """Sample CK-RESET-STAGES after reset assertion/observation."""
    return _record(RESET_GROUP, {
        "stage": stage,
        "exc_valid_after_reset": exc_valid_after_reset,
        "outputs_cleared": outputs_cleared,
    }, matched)


def sample_alloc_request(req_type, allocated_after_edge="allocated",
                          same_cycle_issue="not_issued", fields_match="match", matched=True):
    """Sample CK-ALLOC-REQ after request save/field comparisons."""
    return _record(ALLOC_REQUEST_GROUP, {
        "req_type": req_type,
        "allocated_after_edge": allocated_after_edge,
        "same_cycle_issue": same_cycle_issue,
        "fields_match": fields_match,
    }, matched)


def sample_issue_nc(pending_relation, issue_phase="next_cycle", matched=True):
    """Sample CK-ISSUE-NC when an NC request issues next cycle."""
    return _record(ISSUE_NC_GROUP, {
        "pending_relation": pending_relation,
        "issue_phase": issue_phase,
    }, matched)


def sample_issue_mmio(relation, outcome, matched=True):
    """Sample CK-ISSUE-MMIO / CK-AGE-ISSUE for one MMIO issue decision."""
    return _record(ISSUE_MMIO_GROUP, {"relation": relation, "outcome": outcome}, matched)


def sample_issue_mmio_regphase(phase_evidence, matched=True):
    """Sample CK-ISSUE-MMIO / CK-AGE-ISSUE pendingPtr register phase evidence."""
    return _record(ISSUE_MMIO_REGPHASE_GROUP, {"phase_evidence": phase_evidence}, matched)


def sample_mmiosel(stage_select, matched=True):
    """Sample CK-MMIOSEL-LEVELS for one phase observation."""
    return _record(MMIOSEL_GROUP, {"stage_select": stage_select}, matched)


def sample_mmiosel_contrast(contrast, matched=True):
    """Sample CK-MMIOSEL-LEVELS not-equivalent contrast observation."""
    return _record(MMIOSEL_CONTRAST_GROUP, {"contrast": contrast}, matched)


def sample_req_hold(req_type, backpressure, handshake="exactly_one", fields_match="match", matched=True):
    """Sample CK-REQ-HOLD after the request handshake and field check."""
    return _record(REQ_HOLD_GROUP, {
        "req_type": req_type,
        "backpressure": backpressure,
        "handshake": handshake,
        "fields_match": fields_match,
    }, matched)


def sample_req_cancel(evidence, matched=True):
    """Sample CK-REQ-CANCEL after observing cancel/retry evidence."""
    return _record(REQ_CANCEL_GROUP, {"evidence": evidence}, matched)


def sample_mask(half, pattern, addr3, matched=True):
    """Sample CK-MASK-HALF after the request mask comparison passes."""
    return _record(MASK_GROUP, {"half": half, "pattern": pattern, "addr3": addr3}, matched)


def sample_mask_hold(hold="held_under_backpressure", matched=True):
    """Sample CK-MASK-HALF when mask is held during backpressure."""
    return _record(MASK_HOLD_GROUP, {"hold": hold}, matched)


def sample_id_bind(sid, phase, matched=True):
    """Sample CK-ID-BIND after sid bind/hold/clear observations pass."""
    return _record(ID_BIND_GROUP, {"sid": sid, "phase": phase}, matched)


def sample_id_lifecycle(lifecycle, matched=True):
    """Sample CK-ID-BIND lifecycle hold/clear evidence."""
    return _record(ID_LIFECYCLE_GROUP, {"lifecycle": lifecycle}, matched)


def sample_id_reject(mid, req_valid, rejected="no_change", matched=True):
    """Sample CK-ID-REJECT after a rejected idResp is compared."""
    state = 1 if req_valid else 0
    return _record(ID_REJECT_GROUP, {
        "mid": mid,
        "req_valid_state": state,
        "rejected": rejected,
    }, matched)


def sample_id_reject_follow(follow="legal_bind_after_reject", matched=True):
    """Sample CK-ID-REJECT follow-up legal binding evidence."""
    return _record(ID_REJECT_FOLLOW_GROUP, {"follow": follow}, matched)


def sample_resp(req_type, err_comb, data_pattern, delay, cancel_kind, cancel_result, matched=True):
    """Sample CK-RESP-SAVE after response save/aftermath comparison."""
    return _record(RESP_GROUP, {
        "req_type": req_type,
        "err_comb": err_comb,
        "data_pattern": data_pattern,
        "delay": delay,
        "cancel_kind": cancel_kind,
        "cancel_result": cancel_result,
    }, matched)


def sample_resp_data_walk(bit_index, matched=True):
    """Sample CK-RESP-SAVE / CK-OUT-DATA for one walking-one data bit."""
    return _record(RESP_DATA_WALK_GROUP, {"bit_index": bit_index}, matched)


def sample_wake(req_type, backpressure, lqidx_value, lqidx_flag, matched=True):
    """Sample CK-WAKE-SELECT after wakeup valid/bits comparison."""
    return _record(WAKE_GROUP, {
        "req_type": req_type,
        "backpressure": backpressure,
        "lqidx_value": lqidx_value,
        "lqidx_flag": lqidx_flag,
    }, matched)


def sample_wake_order(order="wakeup_handshake_before_out", matched=True):
    """Sample CK-WAKE-SELECT wakeup-before-Out ordering evidence."""
    return _record(WAKE_ORDER_GROUP, {"order": order}, matched)


def sample_wake_cancel(cancel_phase, ready, result, matched=True):
    """Sample CK-WAKE-CANCEL after cancel phase/ready comparison."""
    return _record(WAKE_CANCEL_GROUP, {
        "cancel_phase": cancel_phase,
        "ready": ready,
        "result": result,
    }, matched)


def sample_out(req_type, err_comb, backpressure, lqidx_value, lqidx_flag,
               payload_match="match", release="released_once", matched=True):
    """Sample CK-OUT-DATA after Out payload/consume/release comparison."""
    return _record(OUT_GROUP, {
        "req_type": req_type,
        "err_comb": err_comb,
        "backpressure": backpressure,
        "lqidx_value": lqidx_value,
        "lqidx_flag": lqidx_flag,
        "payload_match": payload_match,
        "release": release,
    }, matched)


def sample_out_cancel(req_type, cancel_ready, result, matched=True):
    """Sample CK-OUT-CANCEL after s_wait cancel/consume comparison."""
    return _record(OUT_CANCEL_GROUP, {
        "req_type": req_type,
        "cancel_ready": cancel_ready,
        "result": result,
    }, matched)


def sample_exception(err_comb, reserved_bits, rob_idx_checked="match",
                     fullva_checked="match", gpaddr_checked="match",
                     is_hyper_checked="match", is_vs_nonleaf_checked="match",
                     matched=True):
    """Sample CK-EXCEPTION-PAYLOAD / CK-ALLOC-REQ after payload comparison."""
    return _record(EXCEPTION_GROUP, {
        "err_comb": err_comb,
        "reserved_bits": reserved_bits,
        "rob_idx_checked": rob_idx_checked,
        "fullva_checked": fullva_checked,
        "gpaddr_checked": gpaddr_checked,
        "is_hyper_checked": is_hyper_checked,
        "is_vs_nonleaf_checked": is_vs_nonleaf_checked,
    }, matched)


def sample_exception_timing(timing, matched=True):
    """Sample CK-EXCEPTION-PAYLOAD valid timing evidence."""
    return _record(EXCEPTION_TIMING_GROUP, {"timing": timing}, matched)


def sample_flush_early(evidence, matched=True):
    """Sample CK-FLUSH-EARLY evidence."""
    return _record(FLUSH_EARLY_GROUP, {"evidence": evidence}, matched)


def sample_flush_resp(evidence, matched=True):
    """Sample CK-FLUSH-RESP-STICKY evidence."""
    return _record(FLUSH_RESP_GROUP, {"evidence": evidence}, matched)


def sample_flush_wake_out(stage_ready, req_type, result, matched=True):
    """Sample CK-FLUSH-WAKE-OUT after cancel/consume comparison."""
    return _record(FLUSH_WAKE_OUT_GROUP, {
        "stage_ready": stage_ready,
        "req_type": req_type,
        "result": result,
    }, matched)


def sample_age_cancel(relation, outcome, matched=True):
    """Sample CK-AGE-CANCEL after age relation/outcome comparison."""
    return _record(AGE_CANCEL_GROUP, {"relation": relation, "outcome": outcome}, matched)


def sample_age_cancel_samecycle(evidence="new_request_not_cancelled", matched=True):
    """Sample CK-AGE-CANCEL same-cycle req/redirect evidence."""
    return _record(AGE_CANCEL_SAMECYCLE_GROUP, {"evidence": evidence}, matched)


def sample_reuse(release_kind, type_transition, rounds, no_leak,
                 sid_restart="slaveid_valid_restarts_zero", matched=True):
    """Sample CK-REUSE-CYCLE after a reused transaction is fully compared."""
    return _record(REUSE_GROUP, {
        "release_kind": release_kind,
        "type_transition": type_transition,
        "rounds": rounds,
        "no_leak": no_leak,
        "sid_restart": sid_restart,
    }, matched)


def sample_idle(evidence, matched=True):
    """Sample CK-IDLE-STABLE after idle/disabled-input snapshot comparison."""
    return _record(IDLE_GROUP, {"evidence": evidence}, matched)


# ---------------------------------------------------------------------------
# Traceability and consistency self-check
# ---------------------------------------------------------------------------
CHECKPOINT_IDS = (
    "CK-RESET-STAGES",
    "CK-RESET-EXC-PENDING",
    "CK-ALLOC-REQ",
    "CK-ISSUE-NC",
    "CK-ISSUE-MMIO",
    "CK-MMIOSEL-LEVELS",
    "CK-REQ-HOLD",
    "CK-REQ-CANCEL",
    "CK-MASK-HALF",
    "CK-ID-BIND",
    "CK-ID-REJECT",
    "CK-RESP-SAVE",
    "CK-WAKE-SELECT",
    "CK-WAKE-CANCEL",
    "CK-OUT-DATA",
    "CK-OUT-CANCEL",
    "CK-EXCEPTION-PAYLOAD",
    "CK-FLUSH-EARLY",
    "CK-FLUSH-RESP-STICKY",
    "CK-FLUSH-WAKE-OUT",
    "CK-AGE-CANCEL",
    "CK-AGE-ISSUE",
    "CK-REUSE-CYCLE",
    "CK-IDLE-STABLE",
)

CK_COVERAGE = {
    "CK-RESET-STAGES": {
        "points": ("UncacheEntry_1.reset.stage", "UncacheEntry_1.reset.exc_valid_after_reset",
                   "UncacheEntry_1.reset.outputs_cleared"),
        "entries": ("sample_reset",),
    },
    "CK-RESET-EXC-PENDING": {
        "points": (), "entries": (), "disposition": "gap",
        "reason": "FC-RESET-EXC open；缺独立复位合同，不造正式命中",
    },
    "CK-ALLOC-REQ": {
        "points": ("UncacheEntry_1.alloc_request.req_type",
                   "UncacheEntry_1.alloc_request.allocated_after_edge",
                   "UncacheEntry_1.alloc_request.same_cycle_issue",
                   "UncacheEntry_1.alloc_request.fields_match",
                   "UncacheEntry_1.exception.reserved_bits"),
        "entries": ("sample_alloc_request", "sample_exception"),
    },
    "CK-ISSUE-NC": {
        "points": ("UncacheEntry_1.issue_nc.pending_relation",
                   "UncacheEntry_1.issue_nc.issue_phase",
                   "UncacheEntry_1.issue_nc.pending_x_issue"),
        "entries": ("sample_issue_nc",),
    },
    "CK-ISSUE-MMIO": {
        "points": ("UncacheEntry_1.issue_mmio.relation",
                   "UncacheEntry_1.issue_mmio.outcome",
                   "UncacheEntry_1.issue_mmio.relation_x_outcome",
                   "UncacheEntry_1.issue_mmio_regphase.phase_evidence"),
        "entries": ("sample_issue_mmio", "sample_issue_mmio_regphase"),
    },
    "CK-MMIOSEL-LEVELS": {
        "points": ("UncacheEntry_1.mmiosel.stage_select",
                   "UncacheEntry_1.mmiosel_contrast.contrast"),
        "entries": ("sample_mmiosel", "sample_mmiosel_contrast"),
    },
    "CK-REQ-HOLD": {
        "points": ("UncacheEntry_1.req_hold.req_type",
                   "UncacheEntry_1.req_hold.backpressure",
                   "UncacheEntry_1.req_hold.handshake",
                   "UncacheEntry_1.req_hold.fields_match",
                   "UncacheEntry_1.req_hold.type_x_backpressure"),
        "entries": ("sample_req_hold",),
    },
    "CK-REQ-CANCEL": {
        "points": ("UncacheEntry_1.req_cancel.evidence",),
        "entries": ("sample_req_cancel",),
    },
    "CK-MASK-HALF": {
        "points": ("UncacheEntry_1.mask.half", "UncacheEntry_1.mask.pattern",
                   "UncacheEntry_1.mask.addr3", "UncacheEntry_1.mask.half_x_pattern",
                   "UncacheEntry_1.mask_hold.hold"),
        "entries": ("sample_mask", "sample_mask_hold"),
    },
    "CK-ID-BIND": {
        "points": ("UncacheEntry_1.id_bind.sid", "UncacheEntry_1.id_bind.phase",
                   "UncacheEntry_1.id_lifecycle.lifecycle"),
        "entries": ("sample_id_bind", "sample_id_lifecycle"),
    },
    "CK-ID-REJECT": {
        "points": ("UncacheEntry_1.id_reject.mid",
                   "UncacheEntry_1.id_reject.req_valid_state",
                   "UncacheEntry_1.id_reject.rejected",
                   "UncacheEntry_1.id_reject.mid_x_req_valid",
                   "UncacheEntry_1.id_reject_follow.follow"),
        "entries": ("sample_id_reject", "sample_id_reject_follow"),
    },
    "CK-RESP-SAVE": {
        "points": ("UncacheEntry_1.resp.req_type", "UncacheEntry_1.resp.err_comb",
                   "UncacheEntry_1.resp.data_pattern", "UncacheEntry_1.resp.delay",
                   "UncacheEntry_1.resp.cancel_kind", "UncacheEntry_1.resp.cancel_result",
                   "UncacheEntry_1.resp.type_x_err",
                   "UncacheEntry_1.resp_data_walk.bit_index"),
        "entries": ("sample_resp", "sample_resp_data_walk"),
    },
    "CK-WAKE-SELECT": {
        "points": ("UncacheEntry_1.wake.req_type", "UncacheEntry_1.wake.backpressure",
                   "UncacheEntry_1.wake.lqidx_value", "UncacheEntry_1.wake.lqidx_flag",
                   "UncacheEntry_1.wake.type_x_backpressure",
                   "UncacheEntry_1.wake_order.order"),
        "entries": ("sample_wake", "sample_wake_order"),
    },
    "CK-WAKE-CANCEL": {
        "points": ("UncacheEntry_1.wake_cancel.cancel_phase",
                   "UncacheEntry_1.wake_cancel.ready",
                   "UncacheEntry_1.wake_cancel.result",
                   "UncacheEntry_1.wake_cancel.phase_x_ready"),
        "entries": ("sample_wake_cancel",),
    },
    "CK-OUT-DATA": {
        "points": ("UncacheEntry_1.out.req_type", "UncacheEntry_1.out.err_comb",
                   "UncacheEntry_1.out.backpressure", "UncacheEntry_1.out.lqidx_value",
                   "UncacheEntry_1.out.lqidx_flag", "UncacheEntry_1.out.payload_match",
                   "UncacheEntry_1.out.release", "UncacheEntry_1.out.type_x_err",
                   "UncacheEntry_1.out.type_x_backpressure",
                   "UncacheEntry_1.resp_data_walk.bit_index"),
        "entries": ("sample_out", "sample_resp_data_walk"),
    },
    "CK-OUT-CANCEL": {
        "points": ("UncacheEntry_1.out_cancel.req_type",
                   "UncacheEntry_1.out_cancel.cancel_ready",
                   "UncacheEntry_1.out_cancel.result",
                   "UncacheEntry_1.out_cancel.type_x_cancel_ready"),
        "entries": ("sample_out_cancel",),
    },
    "CK-EXCEPTION-PAYLOAD": {
        "points": ("UncacheEntry_1.exception.err_comb",
                   "UncacheEntry_1.exception.reserved_bits",
                   "UncacheEntry_1.exception.rob_idx_checked",
                   "UncacheEntry_1.exception.fullva_checked",
                   "UncacheEntry_1.exception.gpaddr_checked",
                   "UncacheEntry_1.exception.is_hyper_checked",
                   "UncacheEntry_1.exception.is_vs_nonleaf_checked",
                   "UncacheEntry_1.exception_timing.timing"),
        "entries": ("sample_exception", "sample_exception_timing"),
    },
    "CK-FLUSH-EARLY": {
        "points": ("UncacheEntry_1.flush_early.evidence",),
        "entries": ("sample_flush_early",),
    },
    "CK-FLUSH-RESP-STICKY": {
        "points": ("UncacheEntry_1.flush_resp.evidence",),
        "entries": ("sample_flush_resp",),
    },
    "CK-FLUSH-WAKE-OUT": {
        "points": ("UncacheEntry_1.flush_wake_out.stage_ready",
                   "UncacheEntry_1.flush_wake_out.req_type",
                   "UncacheEntry_1.flush_wake_out.result",
                   "UncacheEntry_1.flush_wake_out.stage_ready_x_type"),
        "entries": ("sample_flush_wake_out",),
    },
    "CK-AGE-CANCEL": {
        "points": ("UncacheEntry_1.age_cancel.relation",
                   "UncacheEntry_1.age_cancel.outcome",
                   "UncacheEntry_1.age_cancel.relation_x_outcome",
                   "UncacheEntry_1.age_cancel_samecycle.evidence"),
        "entries": ("sample_age_cancel", "sample_age_cancel_samecycle"),
    },
    "CK-AGE-ISSUE": {
        "points": ("UncacheEntry_1.issue_mmio.relation",
                   "UncacheEntry_1.issue_mmio.outcome",
                   "UncacheEntry_1.issue_mmio.relation_x_outcome",
                   "UncacheEntry_1.issue_mmio_regphase.phase_evidence"),
        "entries": ("sample_issue_mmio", "sample_issue_mmio_regphase"),
    },
    "CK-REUSE-CYCLE": {
        "points": ("UncacheEntry_1.reuse.release_kind",
                   "UncacheEntry_1.reuse.type_transition",
                   "UncacheEntry_1.reuse.rounds", "UncacheEntry_1.reuse.no_leak",
                   "UncacheEntry_1.reuse.sid_restart",
                   "UncacheEntry_1.reuse.release_x_transition"),
        "entries": ("sample_reuse",),
    },
    "CK-IDLE-STABLE": {
        "points": ("UncacheEntry_1.idle.evidence",),
        "entries": ("sample_idle",),
    },
}

NON_PLANNED_MATRIX = {
    "M-RESET-EXC-PENDING": {
        "status": "gap",
        "reason": "FC-RESET-EXC open；缺独立复位合同，不造正式命中",
    },
    "M-ALLOC-OOD": {
        "status": "out-of-domain",
        "reason": "活动 owner 覆盖/同拍 flush 新请求由上层 FreeList/过滤承接",
    },
    "M-REQ-ID-OOD": {
        "status": "out-of-domain",
        "reason": "uncache.req.id/cmd/data 已被裁剪，由父级/总线验证承接",
    },
    "M-RESP-OOD": {
        "status": "out-of-domain",
        "reason": "重复/提前/无 sid 路由 response 由父级/总线协议验证承接",
    },
    "M-EXC-PARENT-OOD": {
        "status": "out-of-domain",
        "reason": "父级异常过滤/汇聚/ROB 提交由上层验证承接",
    },
}


def validate_coverage_model():
    """Mechanical consistency check: every CK has a formal item or gap."""
    errors = []
    seen = set()
    for group in FORMAL_GROUPS:
        name = getattr(group, "name", None) or getattr(group, "instance", None)
        if name in seen:
            errors.append(f"duplicate formal group instance: {name}")
        seen.add(name)
    for ck in CHECKPOINT_IDS:
        if ck not in CK_COVERAGE:
            errors.append(f"missing CK disposition: {ck}")
            continue
        entry = CK_COVERAGE[ck]
        if entry.get("disposition") == "gap":
            if entry.get("points") or entry.get("entries"):
                errors.append(f"gap CK {ck} must not declare formal coverage")
            continue
        if not entry.get("points") or not entry.get("entries"):
            errors.append(f"CK {ck} has no formal coverage item or sample entry")
        for fn_name in entry.get("entries", ()):
            if not callable(globals().get(fn_name)):
                errors.append(f"CK {ck} references missing sample entry {fn_name}")
    return errors
