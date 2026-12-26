"""Functional coverage model for the UncacheEntry DUT.

The model is organised by design requirement / checkpoint (FG -> FC -> CK) and
samples monitor transaction snapshots.  Every formal coverpoint description
starts with the bracketed checkpoint id it traces to.  The environment is the
single producer of snapshots: it calls the matching sample_<event> method
(or sample(event, snapshot)) from its one monitor consume path after the
real DUT snapshot has been captured and compared.

Sampling sources (what each group observes):

* alloc   - request-save and writeback-clear events (allocated, req type,
            mmioSelect, cleared error/slave state).
* issue   - transition from saved request to first uncache.req.valid
            (type, save-cycle valid, pendingPtr delay).
* req     - uncache.req valid/ready/payload observations (backpressure,
            handshake, mask half).
* id_bind - idResp mid match/mismatch and slaveId valid/bits lifecycle.
* resp    - first/duplicate uncache response capture and wake entry.
* wake    - ncWakeup/mmioWakeup valid, lqIdx and pulse.
* out     - ncOut/mmioOut valid, payload, backpressure, release and
            mmioSelect per state.
* exc     - exception valid pulse, metadata and error-bit mapping.
* flush   - redirect.valid=0 normal completion and req_valid=0 idle redirect.
* reset   - asynchronous reset context, immediate clear and post-reset use.
* reuse   - multi-round reuse, idle quiet and reset reuse.

Requirements whose independent oracle is still missing (ROB age / redirect hit
predicate and the exception vector subset) are intentionally not encoded as
formal bins: they remain verification gaps listed in
docs/spec/verification/UncacheEntry.md and are not turned into unreachable
or unproven coverage credit.
"""

from __future__ import annotations

from typing import Any, Mapping

from toffee import Bin, CoverGroupDef, CoverPointDef, CrossDef


# ---------------------------------------------------------------------------
# Traceability: design group / requirement / checkpoint -> coverage group
# ---------------------------------------------------------------------------

GROUP_TRACEABILITY = {
    "alloc": ("FG-ALLOC", "FC-ALLOC", "CK-ALLOC"),
    "issue": ("FG-ISSUE", "FC-ISSUE", "CK-ISSUE"),
    "req": ("FG-REQ", "FC-REQ", "CK-REQ"),
    "id_bind": ("FG-ID", "FC-ID", "CK-ID"),
    "resp": ("FG-RESP", "FC-RESP", "CK-RESP"),
    "wake": ("FG-WAKE", "FC-WAKE", "CK-WAKE"),
    "out": ("FG-OUT", "FC-OUT", "CK-OUT"),
    "exc": ("FG-EXC", "FC-EXC", "CK-EXC"),
    "flush": ("FG-FLUSH", "FC-FLUSH", "CK-FLUSH"),
    "reset": ("FG-RESET", "FC-RESET", "CK-RESET"),
    "reuse": ("FG-REUSE", "FC-REUSE", "CK-REUSE"),
}

# Coverage semantics fixed by this model:
# * Every formal group uses goal=100.0 (the task default, not reduced).
# * Coverpoint and cross goals default to 100.0 with at_least=1; a normal bin
#   is reached when a real DUT snapshot with that value is sampled at least once.
# * Every point/cross keeps weight=1 so all planned observations count equally.
# * No ignore/illegal bins are declared.  Unconfirmed gap/out-of-domain
#   scenarios are not encoded as formal bins instead of being hidden as ignore.
# * Cross include= lists only legal planned combinations; excluded combinations
#   do not receive hits.
# * A bin hit only records that the observation occurred; field correctness and
#   completion are judged by the checkpoint ut_check comparison in the tests.
#
# Sampling contract: one entry per group, stating when the observation is valid
# and where the same snapshot is compared.  The environment monitor is the only
# caller of these sampling entries.

SAMPLING_CONTRACT = {
    "alloc": {
        "event": "alloc",
        "entry": "sample_alloc",
        "condition": "请求保存沿后一拍及 writeback 握手后一拍调用；仅事件快照传入匹配值，空闲拍用不匹配缺省值。",
        "signals": "io_allocated、io_mmioSelect、io_slaveId_valid、响应错误寄存器、req 字段",
        "comparison": "CK-ALLOC 的 ut_check 比较点（M-ALLOC-MMIO-SAVE/MMIO-CLEAR/NC-SAVE/NC-NOSELECT/WB-CLEAR）使用同一快照",
    },
    "issue": {
        "event": "issue",
        "entry": "sample_issue",
        "condition": "请求保存拍、s_idle->s_req 发起拍及 pendingPtr 变化后的观察拍调用。",
        "signals": "io_uncache_req_valid 出现拍、io_rob_pendingPtr 连续拍快照、req.robIdx",
        "comparison": "CK-ISSUE 的 ut_check 比较点（M-ISSUE-NC-TIMING/NOSAVE-VALID、MMIO-EQ-TIMING/PENDING-DELAY）使用同一快照",
    },
    "req": {
        "event": "req",
        "entry": "sample_req",
        "condition": "s_req 有效拍及背压/握手沿调用；仅在 uncache.req.valid 有效拍采样。",
        "signals": "io_uncache_req_valid/ready、payload、paddr[3]、mask 输出",
        "comparison": "CK-REQ 的 ut_check 比较点（M-REQ-BP-HOLD/HANDSHAKE/MASK-LOW/HIGH）使用同一快照",
    },
    "id_bind": {
        "event": "id_bind",
        "entry": "sample_id_bind",
        "condition": "idResp 采样沿后一拍、绑定保持拍、writeback 释放拍及同拍 slaveAck+writeback 调用。",
        "signals": "io_uncache_idResp_valid/mid/sid、io_slaveId_valid/bits、writeback",
        "comparison": "CK-ID 的 ut_check 比较点（M-ID-BIND-MID0/SID-RANGE/HOLD/MID-LOW/HIGH/ALLONES/RELEASE-WB/PRIORITY-WB）使用同一快照",
    },
    "resp": {
        "event": "resp",
        "entry": "sample_resp",
        "condition": "首次响应接受沿后一拍、进入 s_wakeup 拍及 respAccept=1 时重复响应到达拍调用。",
        "signals": "io_uncache_resp_valid/data/nderr/error、状态转移、uncacheData/nderr/derr",
        "comparison": "CK-RESP 的 ut_check 比较点（M-RESP-DATA/ERR-*/ENTER-WAKE/DUP-DATA/ERR）使用同一快照",
    },
    "wake": {
        "event": "wake",
        "entry": "sample_wake",
        "condition": "s_wakeup 有效拍及下一拍撤回观察调用。",
        "signals": "io_ncWakeup_*/io_mmioWakeup_* valid、lqIdx flag/value",
        "comparison": "CK-WAKE 的 ut_check 比较点（M-WAKE-NC/MMIO-VALID/LQIDX/PULSE）使用同一快照",
    },
    "out": {
        "event": "out",
        "entry": "sample_out",
        "condition": "s_wait 有效拍、背压保持拍、握手释放后一拍及各状态 mmioSelect 观察拍调用。",
        "signals": "io_ncOut_*/io_mmioOut_*/io_mmioRawData_lqData、ready、io_mmioSelect、allocated",
        "comparison": "CK-OUT 的 ut_check 比较点（M-OUT-NC/MMIO-HOLD/PAYLOAD/RELEASE/MMIO-INVALID/NC-INVALID/MMIOSELECT-*）使用同一快照",
    },
    "exc": {
        "event": "exc",
        "entry": "sample_exc",
        "condition": "真实 writeback 后一拍 exception.valid 有效拍及再下一拍撤回观察调用。",
        "signals": "io_exception_valid 与导出元信息/exceptionVec_5/19",
        "comparison": "CK-EXC 的 ut_check 比较点（M-EXC-PULSE/META/BIT5/BIT19/NOERROR）使用同一快照",
    },
    "flush": {
        "event": "flush",
        "entry": "sample_flush",
        "condition": "redirect.valid=0 正常完成拍及 req_valid=0 空闲 redirect 观察拍调用。",
        "signals": "io_redirect_valid、allocated、各控制有效输出",
        "comparison": "CK-FLUSH 的 ut_check 比较点（M-FLUSH-NOREDIR/IDLE）使用同一快照；命中/年龄 gap 未编码",
    },
    "reset": {
        "event": "reset",
        "entry": "sample_reset",
        "condition": "异步 reset 拉高瞬间、复位期间时钟沿后及复位释放后新事务完成拍调用。",
        "signals": "io_reset、allocated/slaveId.valid/wakeup/Out/req.valid/mmioSelect/exception.valid",
        "comparison": "CK-RESET 的 ut_check 比较点（M-RESET-IDLE/INFLIGHT-ASYNC/EXC/NEW/NOCOMPLETE）使用同一快照",
    },
    "reuse": {
        "event": "reuse",
        "entry": "sample_reuse",
        "condition": "多轮事务每轮完成拍、新请求保存拍、空闲禁用输入拍及复位后重用完成拍调用。",
        "signals": "各轮 data/sid/error/有效位、allocated、空闲控制输出",
        "comparison": "CK-REUSE 的 ut_check 比较点（M-REUSE-ROUNDS/CLEAR-ERR/NO-LEAK/IDLE-QUIET/UNRELATED-READY/AFTER-RESET）使用同一快照",
    },
}


# ---------------------------------------------------------------------------
# Formal functional coverage groups (capture=True, goal=100)
# ---------------------------------------------------------------------------

ALLOC = CoverGroupDef(
    "alloc",
    (
        CoverPointDef(
            "save_type",
            {"mmio": Bin.values("mmio"), "nc": Bin.values("nc")},
            description="[CK-ALLOC] 请求保存类型：Monitor 在请求接受沿后一拍按 req.nc 快照 req_type",
        ),
        CoverPointDef(
            "allocated_after_save",
            {"allocated": Bin.values(1)},
            description="[CK-ALLOC] 保存沿后一拍 allocated=1（M-ALLOC-MMIO-SAVE/M-ALLOC-NC-SAVE）",
        ),
        CoverPointDef(
            "nc_mmio_select",
            {"low": Bin.values(0)},
            description="[CK-ALLOC] NC 请求保存后 mmioSelect=0（M-ALLOC-NC-NOSELECT）",
        ),
        CoverPointDef(
            "save_clean",
            {"clean": Bin.values(True)},
            description="[CK-ALLOC] 新请求保存后 nderr/derr/slaveId.valid 为 0（M-ALLOC-MMIO-CLEAR）",
        ),
        CoverPointDef(
            "writeback_clear",
            {"cleared": Bin.values(True)},
            description="[CK-ALLOC] writeback 握手后一拍 allocated 与 slaveId.valid 清 0（M-ALLOC-WB-CLEAR）",
        ),
    ),
    (
        CrossDef(
            "save_type_clean",
            ("save_type", "save_clean"),
            include=(("mmio", "clean"), ("nc", "clean")),
            description="[CK-ALLOC] 两种请求类型均观察到保存后干净状态",
        ),
    ),
    goal=100.0,
    description=(
        "对应 FG-ALLOC/FC-ALLOC/CK-ALLOC：观察 io_allocated、io_mmioSelect、"
        "io_slaveId_valid、nderr/derr 及保存请求字段；采样入口为 sample_alloc。"
    ),
)


ISSUE = CoverGroupDef(
    "issue",
    (
        CoverPointDef(
            "issue_type",
            {"nc": Bin.values("nc"), "mmio": Bin.values("mmio")},
            description="[CK-ISSUE] 首次发起 uncache.req.valid 的请求类型：Monitor 在 s_idle->s_req 沿快照",
        ),
        CoverPointDef(
            "save_cycle_req_valid",
            {"low": Bin.values(0)},
            description="[CK-ISSUE] 请求保存拍 uncache.req.valid=0（M-ISSUE-NC-NOSAVE-VALID）",
        ),
        CoverPointDef(
            "issue_timing",
            {"nc_after_save": Bin.values("nc_after_save"),
             "mmio_pending_eq": Bin.values("mmio_pending_eq")},
            description="[CK-ISSUE] NC 保存后下一沿发起；MMIO 在寄存 pendingPtr 等于 robIdx 后发起（M-ISSUE-NC-TIMING/M-ISSUE-MMIO-EQ-TIMING）",
        ),
        CoverPointDef(
            "pending_ptr_delay",
            {"delayed": Bin.values("delayed")},
            description="[CK-ISSUE] pendingPtr 变化经一级寄存延迟一拍参与 MMIO 发起判定（M-ISSUE-MMIO-PENDING-DELAY）",
        ),
    ),
    (
        CrossDef(
            "issue_type_timing",
            ("issue_type", "issue_timing"),
            include=(("nc", "nc_after_save"), ("mmio", "mmio_pending_eq")),
            description="[CK-ISSUE] 两类请求的发起时机均观察",
        ),
    ),
    goal=100.0,
    description=(
        "对应 FG-ISSUE/FC-ISSUE/CK-ISSUE：观察 io_uncache_req_valid 出现拍、"
        "req.robIdx 与 io_rob_pendingPtr 连续拍快照；采样入口为 sample_issue。"
    ),
)


REQ = CoverGroupDef(
    "req",
    (
        CoverPointDef(
            "req_type",
            {"nc": Bin.values("nc"), "mmio": Bin.values("mmio")},
            description="[CK-REQ] 总线请求类型：Monitor 在 s_req 有效拍快照 req.nc",
        ),
        CoverPointDef(
            "req_backpressure",
            {"none": Bin.values("none"), "short": Bin.values("short"), "long": Bin.values("long")},
            description="[CK-REQ] 握手前 ready=0 背压长度分类（M-REQ-BP-HOLD）",
        ),
        CoverPointDef(
            "payload_hold",
            {"held": Bin.values(True)},
            description="[CK-REQ] 背压期间 uncache.req.valid 与 payload 逐拍保持（M-REQ-BP-HOLD）",
        ),
        CoverPointDef(
            "req_handshake",
            {"accepted": Bin.values(True)},
            description="[CK-REQ] valid&&ready 握手并下一拍转 s_resp（M-REQ-HANDSHAKE）",
        ),
        CoverPointDef(
            "mask_half",
            {"low": Bin.values("low"), "high": Bin.values("high")},
            description="[CK-REQ] paddr[3] 选择 mask 低/高 8 位（M-REQ-MASK-LOW/M-REQ-MASK-HIGH）",
        ),
    ),
    (
        CrossDef(
            "req_type_bp",
            ("req_type", "req_backpressure"),
            include=(("nc", "short"), ("nc", "long"), ("mmio", "short"), ("mmio", "long")),
            description="[CK-REQ] NC 与 MMIO 请求均覆盖短/长背压保持",
        ),
    ),
    goal=100.0,
    description=(
        "对应 FG-REQ/FC-REQ/CK-REQ：观察 io_uncache_req_valid/ready 与 payload、"
        "paddr[3] 及 mask 选择；采样入口为 sample_req。"
    ),
)


ID = CoverGroupDef(
    "id_bind",
    (
        CoverPointDef(
            "id_response_kind",
            {"match_mid0": Bin.values("match_mid0"),
             "mismatch_low": Bin.values("mismatch_low"),
             "mismatch_high": Bin.values("mismatch_high"),
             "mismatch_allones": Bin.values("mismatch_allones")},
            description="[CK-ID] idResp mid==0 匹配及非零低位/高位/全 1 端口防御位型（M-ID-BIND-MID0/M-ID-MID-LOW/HIGH/ALLONES）",
        ),
        CoverPointDef(
            "slave_id_value",
            {f"sid_{i}": Bin.values(i) for i in range(16)},
            description="[CK-ID] 绑定 sid 四位 0~15 全范围（M-ID-SID-RANGE）",
        ),
        CoverPointDef(
            "bind_result",
            {"bound": Bin.values(True)},
            description="[CK-ID] mid==0 且 req_valid 时下一拍 slaveId.valid=1（M-ID-BIND-MID0）",
        ),
        CoverPointDef(
            "hold",
            {"held": Bin.values(True)},
            description="[CK-ID] 无释放事件时 slaveId.valid 与 sid 跨拍保持（M-ID-HOLD）",
        ),
        CoverPointDef(
            "release",
            {"wb_release": Bin.values(True)},
            description="[CK-ID] writeback 后一拍 slaveId.valid 清 0（M-ID-RELEASE-WB）",
        ),
        CoverPointDef(
            "priority_wb",
            {"flush_over_ack": Bin.values(True)},
            description="[CK-ID] s_wait 同拍 slaveAck 与 writeback 时 writeback 触发 flush：下一拍 slaveId.valid=0、allocated=0 且 sid 不更新（M-ID-PRIORITY-WB）",
        ),
    ),
    (),
    goal=100.0,
    description=(
        "对应 FG-ID/FC-ID/CK-ID：观察 io_slaveId_valid/bits、io_uncache_idResp_* "
        "及 writeback；采样入口为 sample_id_bind。"
    ),
)


RESP = CoverGroupDef(
    "resp",
    (
        CoverPointDef(
            "response_error",
            {"nderr0_error0": Bin.values("00"), "nderr0_error1": Bin.values("01"),
             "nderr1_error0": Bin.values("10"), "nderr1_error1": Bin.values("11")},
            description="[CK-RESP] 首次响应四种 nderr/error 组合（M-RESP-ERR-00/01/10/11）",
        ),
        CoverPointDef(
            "data_captured",
            {"captured": Bin.values(True)},
            description="[CK-RESP] 首次响应 data 锁存（M-RESP-DATA）",
        ),
        CoverPointDef(
            "enter_wakeup",
            {"entered": Bin.values(True)},
            description="[CK-RESP] 响应后下一拍进入 s_wakeup（M-RESP-ENTER-WAKE）",
        ),
        CoverPointDef(
            "duplicate_data_masked",
            {"masked": Bin.values(True)},
            description="[CK-RESP] respAccept=1 后重复响应不改写已接受 data（M-RESP-DUP-DATA）",
        ),
        CoverPointDef(
            "duplicate_error_masked",
            {"masked": Bin.values(True)},
            description="[CK-RESP] respAccept=1 后重复响应不改写已接受 nderr/derr（M-RESP-DUP-ERR）",
        ),
    ),
    (
        CrossDef(
            "response_error_wakeup",
            ("response_error", "enter_wakeup"),
            include=(("nderr0_error0", "entered"), ("nderr0_error1", "entered"),
                     ("nderr1_error0", "entered"), ("nderr1_error1", "entered")),
            description="[CK-RESP] 四种响应错误组合均进入 wakeup 流程",
        ),
    ),
    goal=100.0,
    description=(
        "对应 FG-RESP/FC-RESP/CK-RESP：观察 io_uncache_resp_*、响应沿后数据/错误"
        "与状态转移；采样入口为 sample_resp。"
    ),
)


WAKE = CoverGroupDef(
    "wake",
    (
        CoverPointDef(
            "wake_type",
            {"nc": Bin.values("nc"), "mmio": Bin.values("mmio")},
            description="[CK-WAKE] s_wakeup 输出对应类型 wakeup（M-WAKE-NC-VALID/M-WAKE-MMIO-VALID）",
        ),
        CoverPointDef(
            "wake_lqidx_match",
            {"match": Bin.values(True)},
            description="[CK-WAKE] wakeup lqIdx 匹配保存请求（M-WAKE-NC-LQIDX/M-WAKE-MMIO-LQIDX）",
        ),
        CoverPointDef(
            "wake_pulse",
            {"single_cycle": Bin.values(True)},
            description="[CK-WAKE] wakeup 单周期脉冲并进入 s_wait（M-WAKE-NC-PULSE/M-WAKE-MMIO-PULSE）",
        ),
    ),
    (
        CrossDef(
            "wake_type_lqidx",
            ("wake_type", "wake_lqidx_match"),
            include=(("nc", "match"), ("mmio", "match")),
            description="[CK-WAKE] 两类 wakeup 均携带匹配 lqIdx",
        ),
    ),
    goal=100.0,
    description=(
        "对应 FG-WAKE/FC-WAKE/CK-WAKE：观察 io_ncWakeup_*/io_mmioWakeup_* valid 与 "
        "lqIdx 及拍序列；采样入口为 sample_wake。"
    ),
)


OUT = CoverGroupDef(
    "out",
    (
        CoverPointDef(
            "out_type",
            {"nc": Bin.values("nc"), "mmio": Bin.values("mmio")},
            description="[CK-OUT] s_wait 对应类型 Out valid：Monitor 按 req.nc 快照",
        ),
        CoverPointDef(
            "out_payload_match",
            {"match": Bin.values(True)},
            description="[CK-OUT] Out payload 匹配请求与响应历史（M-OUT-NC-PAYLOAD/M-OUT-MMIO-PAYLOAD）",
        ),
        CoverPointDef(
            "out_backpressure",
            {"none": Bin.values("none"), "short": Bin.values("short"), "long": Bin.values("long")},
            description="[CK-OUT] 消费握手前 ready=0 背压长度分类（M-OUT-NC-HOLD/M-OUT-MMIO-HOLD）",
        ),
        CoverPointDef(
            "out_hold",
            {"held": Bin.values(True)},
            description="[CK-OUT] 背压期间 Out valid 与 payload 逐拍保持（M-OUT-NC-HOLD/M-OUT-MMIO-HOLD）",
        ),
        CoverPointDef(
            "out_release",
            {"released": Bin.values(True)},
            description="[CK-OUT] 握手后一拍 valid 与 allocated 释放（M-OUT-NC-RELEASE/M-OUT-MMIO-RELEASE）",
        ),
        CoverPointDef(
            "other_out_invalid",
            {"nc_wait_mmio_invalid": Bin.values("nc_wait_mmio_invalid"),
             "mmio_wait_nc_invalid": Bin.values("mmio_wait_nc_invalid")},
            description="[CK-OUT] 等待消费时另一类型 Out valid=0（M-OUT-NC-MMIO-INVALID/M-OUT-MMIO-NC-INVALID）",
        ),
        CoverPointDef(
            "mmio_select_state",
            {"idle_0": Bin.values("idle_0"), "mmio_nonidle_1": Bin.values("mmio_nonidle_1"),
             "nc_nonidle_0": Bin.values("nc_nonidle_0")},
            description="[CK-OUT] mmioSelect 在 idle/MMIO 非 idle/NC 非 idle 的取值（M-OUT-MMIOSELECT-HI/IDLE/NC）",
        ),
    ),
    (
        CrossDef(
            "out_type_bp",
            ("out_type", "out_backpressure"),
            include=(("nc", "short"), ("nc", "long"), ("mmio", "short"), ("mmio", "long")),
            description="[CK-OUT] 两类消费输出均覆盖短/长背压",
        ),
    ),
    goal=100.0,
    description=(
        "对应 FG-OUT/FC-OUT/CK-OUT：观察 io_ncOut_*/io_mmioOut_*/io_mmioRawData_lqData、"
        "ready、writeback 与 io_mmioSelect；采样入口为 sample_out。"
    ),
)


EXC = CoverGroupDef(
    "exc",
    (
        CoverPointDef(
            "exc_error",
            {"no_error": Bin.values("00"), "nderr_only": Bin.values("10"),
             "derr_only": Bin.values("01"), "both": Bin.values("11")},
            description="[CK-EXC] exception 错误位组合，bit5=nderr/bit19=derr（M-EXC-NOERROR/M-EXC-BIT5/M-EXC-BIT19）",
        ),
        CoverPointDef(
            "exc_pulse",
            {"single_cycle": Bin.values(True)},
            description="[CK-EXC] writeback 后一拍 exception.valid=1 再下一拍撤回（M-EXC-PULSE）",
        ),
        CoverPointDef(
            "exc_meta",
            {"match": Bin.values(True)},
            description="[CK-EXC] exception 元信息匹配原请求（M-EXC-META）",
        ),
        CoverPointDef(
            "exc_bit5",
            {"equals_nderr": Bin.values(True)},
            description="[CK-EXC] exceptionVec_5 等于响应 nderr（M-EXC-BIT5）",
        ),
        CoverPointDef(
            "exc_bit19",
            {"equals_derr": Bin.values(True)},
            description="[CK-EXC] exceptionVec_19 等于响应 derr（M-EXC-BIT19）",
        ),
    ),
    (
        CrossDef(
            "exc_error_pulse",
            ("exc_error", "exc_pulse"),
            include=(("no_error", "single_cycle"), ("nderr_only", "single_cycle"),
                     ("derr_only", "single_cycle"), ("both", "single_cycle")),
            description="[CK-EXC] 四种错误组合均产生单周期 exception",
        ),
    ),
    goal=100.0,
    description=(
        "对应 FG-EXC/FC-EXC/CK-EXC：观察 io_exception_valid 与导出元信息/错误位相对"
        "writeback 的拍延迟；采样入口为 sample_exc。"
    ),
)


FLUSH = CoverGroupDef(
    "flush",
    (
        CoverPointDef(
            "no_redirect_complete",
            {"completed": Bin.values(True)},
            description="[CK-FLUSH] redirect.valid=0 时各阶段不取消并完成一次（M-FLUSH-NOREDIR）",
        ),
        CoverPointDef(
            "idle_redirect_unchanged",
            {"unchanged": Bin.values(True)},
            description="[CK-FLUSH] req_valid=0 时 redirect.valid=1 不改变占用或输出（M-FLUSH-IDLE）",
        ),
    ),
    (),
    goal=100.0,
    description=(
        "对应 FG-FLUSH/FC-FLUSH/CK-FLUSH 的可判定部分：观察 redirect.valid=0 正常完成"
        "与 req_valid=0 空闲 redirect；命中/年龄谓词场景仍为 gap，不编码正式 bin；"
        "采样入口为 sample_flush。"
    ),
)


RESET = CoverGroupDef(
    "reset",
    (
        CoverPointDef(
            "reset_context",
            {"idle": Bin.values("idle"), "inflight": Bin.values("inflight")},
            description="[CK-RESET] 复位时上下文：空闲或在途（M-RESET-IDLE-ASYNC/M-RESET-INFLIGHT-ASYNC）",
        ),
        CoverPointDef(
            "async_clear",
            {"cleared": Bin.values(True)},
            description="[CK-RESET] 异步复位立即清控制可见输出（M-RESET-IDLE-ASYNC/M-RESET-INFLIGHT-ASYNC）",
        ),
        CoverPointDef(
            "exc_clear",
            {"cleared": Bin.values(True)},
            description="[CK-RESET] 复位期间时钟沿后 exception.valid=0（M-RESET-IDLE-EXC）",
        ),
        CoverPointDef(
            "new_complete",
            {"completed": Bin.values(True)},
            description="[CK-RESET] 复位释放后新请求完整完成（M-RESET-IDLE-NEW/M-RESET-INFLIGHT-NEW）",
        ),
        CoverPointDef(
            "no_old_complete",
            {"none": Bin.values(True)},
            description="[CK-RESET] 复位后旧事务无 wakeup/Out/exception 残留完成（M-RESET-INFLIGHT-NOCOMPLETE）",
        ),
    ),
    (
        CrossDef(
            "reset_context_clear",
            ("reset_context", "async_clear"),
            include=(("idle", "cleared"), ("inflight", "cleared")),
            description="[CK-RESET] 空闲与在途复位均立即清控制输出",
        ),
        CrossDef(
            "reset_context_new",
            ("reset_context", "new_complete"),
            include=(("idle", "completed"), ("inflight", "completed")),
            description="[CK-RESET] 空闲与在途复位后新请求均完成",
        ),
    ),
    goal=100.0,
    description=(
        "对应 FG-RESET/FC-RESET/CK-RESET：观察 io_reset 期间与释放后的控制可见输出、"
        "exception.valid 及新事务完成；采样入口为 sample_reset。"
    ),
)


REUSE = CoverGroupDef(
    "reuse",
    (
        CoverPointDef(
            "round_type",
            {"nc": Bin.values("nc"), "mmio": Bin.values("mmio")},
            description="[CK-REUSE] 多轮事务每轮请求类型（M-REUSE-ROUNDS）",
        ),
        CoverPointDef(
            "round_transition",
            {"nc_to_mmio": Bin.values("nc_to_mmio"), "mmio_to_nc": Bin.values("mmio_to_nc")},
            description="[CK-REUSE] 相邻轮次类型切换（M-REUSE-ROUNDS）",
        ),
        CoverPointDef(
            "clear_error_state",
            {"cleared": Bin.values(True)},
            description="[CK-REUSE] 新请求清除旧 nderr/derr 与 slaveAccept（M-REUSE-CLEAR-ERR）",
        ),
        CoverPointDef(
            "start_state_clean",
            {"no_stale_valid": Bin.values(True)},
            description="[CK-REUSE] 轮次间无旧 sid/data/error/取消状态泄漏（M-REUSE-NO-LEAK）",
        ),
        CoverPointDef(
            "idle_quiet",
            {"quiet": Bin.values(True)},
            description="[CK-REUSE] 空闲禁用输入不改变占用或有效输出（M-REUSE-IDLE-QUIET）",
        ),
        CoverPointDef(
            "unrelated_ready",
            {"no_side_effect": Bin.values(True)},
            description="[CK-REUSE] 空闲时无关 ready 翻转不产生副作用（M-REUSE-UNRELATED-READY）",
        ),
        CoverPointDef(
            "after_reset_complete",
            {"completed": Bin.values(True)},
            description="[CK-REUSE] 复位后重用新事务不继承旧状态并完成（M-REUSE-AFTER-RESET）",
        ),
    ),
    (),
    goal=100.0,
    description=(
        "对应 FG-REUSE/FC-REUSE/CK-REUSE：观察多轮输出、清错、空闲静默与复位后重用；"
        "采样入口为 sample_reuse。"
    ),
)


FORMAL_DEFINITIONS = {
    "alloc": ALLOC,
    "issue": ISSUE,
    "req": REQ,
    "id_bind": ID,
    "resp": RESP,
    "wake": WAKE,
    "out": OUT,
    "exc": EXC,
    "flush": FLUSH,
    "reset": RESET,
    "reuse": REUSE,
}

INSTANCE_NAMES = {name: f"UncacheEntry.{name}" for name in FORMAL_DEFINITIONS}


# ---------------------------------------------------------------------------
# Sampling entry and per-event snapshot methods
# ---------------------------------------------------------------------------


def _fields(snapshot: Mapping[str, Any] | None, defaults: Mapping[str, Any], **overrides: Any) -> dict[str, Any]:
    """Build a complete sampling dict; every point field is always present."""
    data = dict(defaults)
    if snapshot:
        data.update(snapshot)
    data.update(overrides)
    return data


class UncacheEntryCoverage:
    """Own the formal coverage groups and sample monitor snapshots.

    The environment's single monitor consume path calls sample(event, snapshot)
    (or the matching sample_<event> method) after capturing the real DUT
    snapshot at the documented observation point.  Snapshot keys correspond
    to the coverpoint source names; omitted keys use non-matching defaults
    so a group can be sampled on each of its own event kinds without inventing
    hits.
    """

    def __init__(self) -> None:
        self.alloc = ALLOC.instantiate("UncacheEntry.alloc")
        self.issue = ISSUE.instantiate("UncacheEntry.issue")
        self.req = REQ.instantiate("UncacheEntry.req")
        self.id_bind = ID.instantiate("UncacheEntry.id_bind")
        self.resp = RESP.instantiate("UncacheEntry.resp")
        self.wake = WAKE.instantiate("UncacheEntry.wake")
        self.out = OUT.instantiate("UncacheEntry.out")
        self.exc = EXC.instantiate("UncacheEntry.exc")
        self.flush = FLUSH.instantiate("UncacheEntry.flush")
        self.reset = RESET.instantiate("UncacheEntry.reset")
        self.reuse = REUSE.instantiate("UncacheEntry.reuse")
        self.groups = {
            "alloc": self.alloc,
            "issue": self.issue,
            "req": self.req,
            "id_bind": self.id_bind,
            "resp": self.resp,
            "wake": self.wake,
            "out": self.out,
            "exc": self.exc,
            "flush": self.flush,
            "reset": self.reset,
            "reuse": self.reuse,
        }

    def sample(self, event: str, snapshot: Mapping[str, Any] | None = None, **overrides: Any) -> None:
        """Single sampling entry used by the environment monitor."""
        handler = getattr(self, f"sample_{event}", None)
        if handler is None:
            raise ValueError(f"unknown coverage sampling event: {event!r}")
        handler(snapshot, **overrides)

    def sample_alloc(self, snapshot: Mapping[str, Any] | None = None, **overrides: Any) -> None:
        """Sample request save / writeback-clear observation (CK-ALLOC)."""
        data = _fields(snapshot, {
            "save_type": "none",
            "allocated_after_save": -1,
            "nc_mmio_select": -1,
            "save_clean": False,
            "writeback_clear": False,
        }, **overrides)
        self.alloc.sample(data)

    def sample_issue(self, snapshot: Mapping[str, Any] | None = None, **overrides: Any) -> None:
        """Sample request save -> issue timing observation (CK-ISSUE)."""
        data = _fields(snapshot, {
            "issue_type": "none",
            "save_cycle_req_valid": -1,
            "issue_timing": "none",
            "pending_ptr_delay": "none",
        }, **overrides)
        self.issue.sample(data)

    def sample_req(self, snapshot: Mapping[str, Any] | None = None, **overrides: Any) -> None:
        """Sample uncache.req backpressure / handshake / mask observation (CK-REQ)."""
        data = _fields(snapshot, {
            "req_type": "none",
            "req_backpressure": "unobserved",
            "payload_hold": False,
            "req_handshake": False,
            "mask_half": "none",
        }, **overrides)
        self.req.sample(data)

    def sample_id_bind(self, snapshot: Mapping[str, Any] | None = None, **overrides: Any) -> None:
        """Sample idResp / slaveId bind, hold and release observation (CK-ID)."""
        data = _fields(snapshot, {
            "id_response_kind": "none",
            "slave_id_value": -1,
            "bind_result": False,
            "hold": False,
            "release": False,
            "priority_wb": False,
        }, **overrides)
        self.id_bind.sample(data)

    def sample_resp(self, snapshot: Mapping[str, Any] | None = None, **overrides: Any) -> None:
        """Sample uncache response capture / duplicate / wake entry observation (CK-RESP)."""
        data = _fields(snapshot, {
            "response_error": "none",
            "data_captured": False,
            "enter_wakeup": False,
            "duplicate_data_masked": False,
            "duplicate_error_masked": False,
        }, **overrides)
        self.resp.sample(data)

    def sample_wake(self, snapshot: Mapping[str, Any] | None = None, **overrides: Any) -> None:
        """Sample wakeup type / lqIdx / pulse observation (CK-WAKE)."""
        data = _fields(snapshot, {
            "wake_type": "none",
            "wake_lqidx_match": False,
            "wake_pulse": False,
        }, **overrides)
        self.wake.sample(data)

    def sample_out(self, snapshot: Mapping[str, Any] | None = None, **overrides: Any) -> None:
        """Sample Out hold / payload / release / mmioSelect observation (CK-OUT)."""
        data = _fields(snapshot, {
            "out_type": "none",
            "out_payload_match": False,
            "out_backpressure": "unobserved",
            "out_hold": False,
            "out_release": False,
            "other_out_invalid": "none",
            "mmio_select_state": "none",
        }, **overrides)
        self.out.sample(data)

    def sample_exc(self, snapshot: Mapping[str, Any] | None = None, **overrides: Any) -> None:
        """Sample exception pulse / metadata / error-bit observation (CK-EXC)."""
        data = _fields(snapshot, {
            "exc_error": "none",
            "exc_pulse": False,
            "exc_meta": False,
            "exc_bit5": False,
            "exc_bit19": False,
        }, **overrides)
        self.exc.sample(data)

    def sample_flush(self, snapshot: Mapping[str, Any] | None = None, **overrides: Any) -> None:
        """Sample non-cancel / idle redirect observation (CK-FLUSH)."""
        data = _fields(snapshot, {
            "no_redirect_complete": False,
            "idle_redirect_unchanged": False,
        }, **overrides)
        self.flush.sample(data)

    def sample_reset(self, snapshot: Mapping[str, Any] | None = None, **overrides: Any) -> None:
        """Sample reset context / clear / post-reset completion observation (CK-RESET)."""
        data = _fields(snapshot, {
            "reset_context": "none",
            "async_clear": False,
            "exc_clear": False,
            "new_complete": False,
            "no_old_complete": False,
        }, **overrides)
        self.reset.sample(data)

    def sample_reuse(self, snapshot: Mapping[str, Any] | None = None, **overrides: Any) -> None:
        """Sample multi-round reuse / idle quiet observation (CK-REUSE)."""
        data = _fields(snapshot, {
            "round_type": "none",
            "round_transition": "none",
            "clear_error_state": False,
            "start_state_clean": False,
            "idle_quiet": False,
            "unrelated_ready": False,
            "after_reset_complete": False,
        }, **overrides)
        self.reuse.sample(data)

    def report(self) -> dict[str, dict[str, Any]]:
        """Local report of all formal groups (diagnostic only, not run credit)."""
        return {name: group.report() for name, group in self.groups.items()}


def create_coverage() -> UncacheEntryCoverage:
    """Instantiate all formal coverage groups for one test environment."""
    return UncacheEntryCoverage()


def coverage_traceability() -> dict[str, tuple[str, str, str]]:
    """Expose the requirement/checkpoint mapping for consistency self-checks."""
    return dict(GROUP_TRACEABILITY)


def sampling_contract() -> dict[str, dict[str, str]]:
    """Expose the sampling condition/signal/comparison contract per group."""
    return {name: dict(entry) for name, entry in SAMPLING_CONTRACT.items()}
