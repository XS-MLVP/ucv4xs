"""Functional coverage model for ProbeQueue.

The formal groups below sample transaction-level observations captured by the
environment/monitor.  They are definitions only; reaching a bin is not proof
that a DUT result was compared.  Gap-only matrix rows remain tracked in
``docs/spec/verification/ProbeQueue.md`` and are not turned into mandatory hits.
"""

from toffee import Bin, CoverGroupDef, CoverPointDef


PROBE_ACCEPT = CoverGroupDef(
    "probe_accept",
    (
        CoverPointDef(
            "accept_event",
            {
                "idle_ready": Bin.values("idle_ready"),
                "fire": Bin.values("fire"),
            },
            description="[CK-PROBE-ACCEPT] B 通道空闲 ready 观察与 valid&&ready 受理沿",
        ),
    ),
    description="FG-PROBE-ISSUE: probe B 通道受理条件与握手事件",
)

PROBE_FIELDS = CoverGroupDef(
    "probe_fields",
    (
        CoverPointDef(
            "param",
            {str(value): Bin.values(value) for value in range(4)},
            description="[CK-PROBE-PARAM] B.param 四个 2-bit 编码的透传",
        ),
        CoverPointDef(
            "alias",
            {str(value): Bin.values(value) for value in range(4)},
            description="[CK-PROBE-VADDR] B.data[2:1] 四个别名索引取值",
        ),
        CoverPointDef(
            "need_data",
            {"zero": Bin.values(0), "one": Bin.values(1)},
            description="[CK-PROBE-FIELDS] B.data[0] needData 的 0/1 映射",
        ),
        CoverPointDef(
            "entry_id",
            {str(value): Bin.values(value) for value in range(8)},
            description="[CK-PROBE-ID, CK-ALLOC-ORDER] 8 个 probe 条目号的实际请求身份",
        ),
        CoverPointDef(
            "encoding",
            {"probe": Bin.values("probe")},
            description="[CK-PROBE-ID] probe 请求 cmd/local_evict 编码观测",
        ),
    ),
    description="FG-PROBE-ISSUE: 已受理 probe 请求的字段、身份与编码",
)

PROBE_ALLOC = CoverGroupDef(
    "probe_alloc",
    (
        CoverPointDef(
            "alloc_event",
            {
                "lowest_order": Bin.values("lowest_order"),
                "full_reject": Bin.values("full_reject"),
                "reuse_after_resp": Bin.values("reuse_after_resp"),
            },
            description="[CK-ALLOC-ORDER] 最低空闲分配、满队列反压与响应后复用",
        ),
    ),
    description="FG-PROBE-ISSUE: probe 条目分配与释放复用",
)

PROBE_STABILITY = CoverGroupDef(
    "probe_stability",
    (
        CoverPointDef(
            "stability_event",
            {
                "hold_ready0": Bin.values("hold_ready0"),
                "single_consume": Bin.values("single_consume"),
            },
            description="[CK-PIPE-REQ-STABLE] ready=0 保持稳定与握手后仅消费一次",
        ),
    ),
    description="FG-PROBE-ISSUE: MainPipe 请求呈现与背压稳定性",
)

LRSC_BLOCK = CoverGroupDef(
    "lrsc_block",
    (
        CoverPointDef(
            "lrsc_event",
            {
                "same_blocked": Bin.values("same_blocked"),
                "same_released": Bin.values("same_released"),
                "other_allowed": Bin.values("other_allowed"),
            },
            description="[CK-LRSC-BLOCK, CK-LRSC-OTHER-BLOCK] 同块抑制/释放与异块放行",
        ),
    ),
    description="FG-PROBE-BLOCK: LR/SC 同块与异块阻塞结果域",
)

RESVSET_BLOCK = CoverGroupDef(
    "resvset_block",
    (
        CoverPointDef(
            "resvset_event",
            {
                "update_blocked_next": Bin.values("update_blocked_next"),
                "update_restored": Bin.values("update_restored"),
                "selected_probe_blocked": Bin.values("selected_probe_blocked"),
                "selected_tag_blocked": Bin.values("selected_tag_blocked"),
                "selected_data_blocked": Bin.values("selected_data_blocked"),
                "selected_released": Bin.values("selected_released"),
            },
            description="[CK-UPDATE-RESV, CK-RESVSET-SELECTED] update_resv_set 与已选 probe/tag/data 请求阻塞恢复",
        ),
    ),
    description="FG-PROBE-BLOCK: resvsetProbeBlock 对已选请求的阻塞与释放",
)

ENTRY_BUSY = CoverGroupDef(
    "entry_busy",
    (
        CoverPointDef(
            "busy_event",
            {
                "busy_hold": Bin.values("busy_hold"),
                "reuse_after_resp": Bin.values("reuse_after_resp"),
            },
            description="[CK-ENTRY-BUSY] 握手后条目占用与响应释放后复用",
        ),
    ),
    description="FG-PROBE-LIFECYCLE: probe 条目等待响应期间占用",
)

PIPE_RESP = CoverGroupDef(
    "pipe_resp",
    (
        CoverPointDef(
            "resp_event",
            {
                "replay0": Bin.values("replay0"),
                "replay1": Bin.values("replay1"),
                "mismatch": Bin.values("mismatch"),
            },
            description="[CK-PIPE-RESP] 匹配 replay=0/1 与不匹配 id 响应结果域",
        ),
    ),
    description="FG-PROBE-LIFECYCLE: MainPipe 响应与重放",
)

REPLAY_RETRY = CoverGroupDef(
    "replay_retry",
    (
        CoverPointDef(
            "retry_event",
            {
                "evict_busy_suppress": Bin.values("evict_busy_suppress"),
                "reissued": Bin.values("reissued"),
            },
            description="[CK-REPLAY-RETRY] evict 忙时抑制与空闲后重发",
        ),
    ),
    description="FG-PROBE-LIFECYCLE: replay 与 evict 互锁重试",
)

EVICT_ACCEPT = CoverGroupDef(
    "evict_accept",
    (
        CoverPointDef(
            "evict_accept_event",
            {
                "tag_accept": Bin.values("tag_accept"),
                "data_accept": Bin.values("data_accept"),
                "tag_busy_reject": Bin.values("tag_busy_reject"),
                "data_busy_reject": Bin.values("data_busy_reject"),
            },
            description="[CK-EVICT-ACCEPT] tag/data evict 空闲受理与忙时拒绝",
        ),
    ),
    description="FG-EVICT: local evict 两路受理条件",
)

EVICT_FIELDS = CoverGroupDef(
    "evict_fields",
    (
        CoverPointDef(
            "evict_kind",
            {
                "tag_fields": Bin.values("tag_fields"),
                "data_fields": Bin.values("data_fields"),
            },
            description="[CK-EVICT-FIELDS] tag/data evict 请求字段编码观测",
        ),
    ),
    description="FG-EVICT: local evict 请求字段",
)

EVICT_DONE = CoverGroupDef(
    "evict_done",
    (
        CoverPointDef(
            "evict_done_event",
            {
                "tag_bits1": Bin.values("tag_bits1"),
                "data_bits0": Bin.values("data_bits0"),
                "probe0_no_reissue": Bin.values("probe0_no_reissue"),
                "probe1_reissue": Bin.values("probe1_reissue"),
            },
            description="[CK-EVICT-DONE] bits 选择、probe=0 无重发与 probe=1 匹配重发",
        ),
    ),
    description="FG-EVICT: evict done 位选择与 probe 重放",
)

EVICT_RESP_ARB = CoverGroupDef(
    "evict_resp_arb",
    (
        CoverPointDef(
            "evict_resp_event",
            {
                "defer": Bin.values("defer"),
                "tag_first": Bin.values("tag_first"),
                "data_after": Bin.values("data_after"),
            },
            description="[CK-EVICT-RESP-ARB] 外部响应忙时推迟与释放后 tag 优先",
        ),
    ),
    description="FG-EVICT: evict done 响应仲裁",
)

ARBITRATION = CoverGroupDef(
    "arbitration",
    (
        CoverPointDef(
            "arb_event",
            {
                "multi_valid": Bin.values("multi_valid"),
                "backpressure": Bin.values("backpressure"),
                "all_served": Bin.values("all_served"),
            },
            description="[CK-ARB-RR] 10 路多源同拍、背压保持与全部服务",
        ),
    ),
    description="FG-ARB: 10 路轮询仲裁",
)

PERF = CoverGroupDef(
    "perf",
    (
        CoverPointDef(
            "perf_event",
            {
                "handshake_pulse": Bin.values("handshake_pulse"),
                "bucket_lt2": Bin.values("bucket_lt2"),
                "bucket_3_4": Bin.values("bucket_3_4"),
                "bucket_5_6": Bin.values("bucket_5_6"),
                "bucket_gt6": Bin.values("bucket_gt6"),
                "occupancy_2_none": Bin.values("occupancy_2_none"),
            },
            description="[CK-PERF] 握手脉冲、占用分桶与占用=2 空桶",
        ),
    ),
    description="FG-PERF: perf_0..4 事件与分桶",
)

RESET = CoverGroupDef(
    "reset",
    (
        CoverPointDef(
            "reset_event",
            {
                "in_flight_reset": Bin.values("in_flight_reset"),
                "recover_after_reset": Bin.values("recover_after_reset"),
            },
            description="[CK-RESET] 在途异步复位与释放后恢复",
        ),
    ),
    description="FG-RESET: 复位清空与恢复",
)


COVERAGE_DEFINITIONS = {
    "probe_queue.probe_accept": PROBE_ACCEPT,
    "probe_queue.probe_fields": PROBE_FIELDS,
    "probe_queue.probe_alloc": PROBE_ALLOC,
    "probe_queue.probe_stability": PROBE_STABILITY,
    "probe_queue.lrsc_block": LRSC_BLOCK,
    "probe_queue.resvset_block": RESVSET_BLOCK,
    "probe_queue.entry_busy": ENTRY_BUSY,
    "probe_queue.pipe_resp": PIPE_RESP,
    "probe_queue.replay_retry": REPLAY_RETRY,
    "probe_queue.evict_accept": EVICT_ACCEPT,
    "probe_queue.evict_fields": EVICT_FIELDS,
    "probe_queue.evict_done": EVICT_DONE,
    "probe_queue.evict_resp_arb": EVICT_RESP_ARB,
    "probe_queue.arbitration": ARBITRATION,
    "probe_queue.perf": PERF,
    "probe_queue.reset": RESET,
}


class ProbeQueueCoverage:
    """Coverage model whose methods are the single monitor sampling path."""

    def __init__(self):
        self.probe_accept = PROBE_ACCEPT.instantiate("probe_queue.probe_accept")
        self.probe_fields = PROBE_FIELDS.instantiate("probe_queue.probe_fields")
        self.probe_alloc = PROBE_ALLOC.instantiate("probe_queue.probe_alloc")
        self.probe_stability = PROBE_STABILITY.instantiate("probe_queue.probe_stability")
        self.lrsc_block = LRSC_BLOCK.instantiate("probe_queue.lrsc_block")
        self.resvset_block = RESVSET_BLOCK.instantiate("probe_queue.resvset_block")
        self.entry_busy = ENTRY_BUSY.instantiate("probe_queue.entry_busy")
        self.pipe_resp = PIPE_RESP.instantiate("probe_queue.pipe_resp")
        self.replay_retry = REPLAY_RETRY.instantiate("probe_queue.replay_retry")
        self.evict_accept = EVICT_ACCEPT.instantiate("probe_queue.evict_accept")
        self.evict_fields = EVICT_FIELDS.instantiate("probe_queue.evict_fields")
        self.evict_done = EVICT_DONE.instantiate("probe_queue.evict_done")
        self.evict_resp_arb = EVICT_RESP_ARB.instantiate("probe_queue.evict_resp_arb")
        self.arbitration = ARBITRATION.instantiate("probe_queue.arbitration")
        self.perf = PERF.instantiate("probe_queue.perf")
        self.reset = RESET.instantiate("probe_queue.reset")
        self.groups = {
            "probe_queue.probe_accept": self.probe_accept,
            "probe_queue.probe_fields": self.probe_fields,
            "probe_queue.probe_alloc": self.probe_alloc,
            "probe_queue.probe_stability": self.probe_stability,
            "probe_queue.lrsc_block": self.lrsc_block,
            "probe_queue.resvset_block": self.resvset_block,
            "probe_queue.entry_busy": self.entry_busy,
            "probe_queue.pipe_resp": self.pipe_resp,
            "probe_queue.replay_retry": self.replay_retry,
            "probe_queue.evict_accept": self.evict_accept,
            "probe_queue.evict_fields": self.evict_fields,
            "probe_queue.evict_done": self.evict_done,
            "probe_queue.evict_resp_arb": self.evict_resp_arb,
            "probe_queue.arbitration": self.arbitration,
            "probe_queue.perf": self.perf,
            "probe_queue.reset": self.reset,
        }

    def sample_accept(self, event, *, metadata=None):
        return self.probe_accept.sample({"accept_event": event}, metadata=metadata)

    def sample_fields(
        self,
        *,
        param,
        alias,
        need_data,
        entry_id,
        encoding="probe",
        metadata=None,
    ):
        return self.probe_fields.sample(
            {
                "param": param,
                "alias": alias,
                "need_data": need_data,
                "entry_id": entry_id,
                "encoding": encoding,
            },
            metadata=metadata,
        )

    def sample_alloc(self, event, *, metadata=None):
        return self.probe_alloc.sample({"alloc_event": event}, metadata=metadata)

    def sample_stability(self, event, *, metadata=None):
        return self.probe_stability.sample({"stability_event": event}, metadata=metadata)

    def sample_lrsc(self, event, *, metadata=None):
        return self.lrsc_block.sample({"lrsc_event": event}, metadata=metadata)

    def sample_resvset(self, event, *, metadata=None):
        return self.resvset_block.sample({"resvset_event": event}, metadata=metadata)

    def sample_entry_busy(self, event, *, metadata=None):
        return self.entry_busy.sample({"busy_event": event}, metadata=metadata)

    def sample_pipe_resp(self, event, *, metadata=None):
        return self.pipe_resp.sample({"resp_event": event}, metadata=metadata)

    def sample_replay_retry(self, event, *, metadata=None):
        return self.replay_retry.sample({"retry_event": event}, metadata=metadata)

    def sample_evict_accept(self, event, *, metadata=None):
        return self.evict_accept.sample({"evict_accept_event": event}, metadata=metadata)

    def sample_evict_fields(self, event, *, metadata=None):
        return self.evict_fields.sample({"evict_kind": event}, metadata=metadata)

    def sample_evict_done(self, event, *, metadata=None):
        return self.evict_done.sample({"evict_done_event": event}, metadata=metadata)

    def sample_evict_resp_arb(self, event, *, metadata=None):
        return self.evict_resp_arb.sample({"evict_resp_event": event}, metadata=metadata)

    def sample_arbitration(self, event, *, metadata=None):
        return self.arbitration.sample({"arb_event": event}, metadata=metadata)

    def sample_perf(self, event, *, metadata=None):
        return self.perf.sample({"perf_event": event}, metadata=metadata)

    def sample_reset(self, event, *, metadata=None):
        return self.reset.sample({"reset_event": event}, metadata=metadata)


def instantiate_coverage():
    """Create one independent formal group instance per defined group."""
    return ProbeQueueCoverage().groups
