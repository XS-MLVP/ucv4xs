from toffee import Bin, CoverGroupDef, CoverPointDef, CrossDef


ACCEPT = CoverGroupDef(
    "accept",
    (
        CoverPointDef(
            "req_outcome",
            {
                "accepted": Bin.values("accepted"),
                "full_blocked": Bin.values("full_blocked"),
                "duplicate_blocked": Bin.values("duplicate_blocked"),
            },
            description="[CK-ACC-01, CK-ACC-02] 请求握手沿实测 io_req_ready 与独立在途历史分类",
        ),
        CoverPointDef(
            "accepted_channel",
            {
                "channel0": Bin.values(0),
                "channel1": Bin.values(1),
            },
            description="[CK-ACC-01, CK-RSP-02] 已接受请求 addr[6] 指定通道（DUT 实测握手沿）",
        ),
    ),
    description="请求受理、容量与通道分布",
)

RELEASE = CoverGroupDef(
    "release",
    (
        CoverPointDef(
            "kind",
            {
                "release_data": Bin.values(7),
                "probe_ack_data": Bin.values(5),
                "release": Bin.values(6),
                "probe_ack": Bin.values(4),
            },
            description="[CK-RSP-01] C 首拍握手沿实测 opcode 结果域",
        ),
        CoverPointDef(
            "channel",
            {"channel0": Bin.values(0), "channel1": Bin.values(1)},
            description="[CK-RSP-02] C 首拍实测响应通道与 addr[6] 一致",
        ),
        CoverPointDef(
            "beats",
            {"one": Bin.values(1), "two": Bin.values(2)},
            description="[CK-RSP-03] C 事务完成时实测握手拍数",
        ),
        CoverPointDef(
            "data_order",
            {"low_then_high": Bin.values("low_then_high")},
            description="[CK-RSP-04] 双拍事务完成时按两拍观测数据分类",
        ),
    ),
    (
        CrossDef(
            "kind_x_channel",
            ("kind", "channel"),
            description="[CK-RSP-01, CK-RSP-02] 四种响应结果域与双通道交叉",
        ),
    ),
    description="C 响应类型、通道、拍数与数据顺序",
)

ACK = CoverGroupDef(
    "ack",
    (
        CoverPointDef(
            "hold_until_ack",
            {
                "release_held": Bin.values("release_held"),
                "probe_released_on_c": Bin.values("probe_released_on_c"),
            },
            description="[CK-LIF-01] 主动Release最后C拍后等待D ack；非主动ProbeAck最后C拍后实测同块解除阻塞（Probe 完成即释放按 TileLink 推断）",
        ),
        CoverPointDef(
            "ack_outcome",
            {
                "matching_released": Bin.values("matching_released"),
                "mismatch_kept": Bin.values("mismatch_kept"),
            },
            description="[CK-LIF-01] 发送匹配/不匹配 source 的 D ack 后实测条目释放或保持",
        ),
        CoverPointDef(
            "ack_isolation",
            {
                "only_matching_released": Bin.values("only_matching_released"),
            },
            description="[CK-SRC-01] 多条目在途时匹配 ack 仅释放对应 source 并保持其余占用",
        ),
    ),
    description="条目 C 完成后的等待 ack、释放与隔离",
)

BLOCK = CoverGroupDef(
    "block",
    (
        CoverPointDef(
            "relation",
            {
                "same_block_blocked": Bin.values("same_block_blocked"),
                "other_block_unblocked": Bin.values("other_block_unblocked"),
                "invalid_unblocked": Bin.values("invalid_unblocked"),
                "released_unblocked": Bin.values("released_unblocked"),
            },
            description="[CK-BLK-01] 占用与释放阶段组合输出 io_block_miss_req 实测分类",
        ),
    ),
    description="miss 冲突阻塞与释放解除",
)

BACKPRESSURE = CoverGroupDef(
    "backpressure",
    (
        CoverPointDef(
            "stall_context",
            {
                "single_beat_hold": Bin.values("single_beat_hold"),
                "double_beat_between_hold": Bin.values("double_beat_between_hold"),
            },
            description="[CK-BP-01] valid&&!ready 多拍保持且 payload 稳定检查通过时按单/双拍分类",
        ),
    ),
    description="C 通道握手背压稳定性",
)

CONCURRENCY = CoverGroupDef(
    "concurrency",
    (
        CoverPointDef(
            "outstanding",
            {
                "single": Bin.range(1, 1),
                "multiple": Bin.range(2, 17),
                "full_18": Bin.range(18, 18),
            },
            description="[CK-ARB-01, CK-ACC-02] 请求握手后按独立账本在途条目数分桶",
        ),
        CoverPointDef(
            "completion_channel",
            {"channel0": Bin.values(0), "channel1": Bin.values(1)},
            description="[CK-ARB-01, CK-RSP-02] 已完成 C 事务按实际归属通道分桶",
        ),
        CoverPointDef(
            "source_behavior",
            {
                "unique_inflight": Bin.values("unique_inflight"),
                "multi_beat_stable": Bin.values("multi_beat_stable"),
            },
            description="[CK-SRC-01] 多条目在途 source 唯一性及双拍内 source 稳定性实测分类",
        ),
    ),
    description="多条目/双通道并发与 source 身份",
)

FORMAL_GROUPS = {
    "writeback_queue.accept": ACCEPT,
    "writeback_queue.release": RELEASE,
    "writeback_queue.ack": ACK,
    "writeback_queue.block": BLOCK,
    "writeback_queue.backpressure": BACKPRESSURE,
    "writeback_queue.concurrency": CONCURRENCY,
}


def create_formal_groups(capture=True):
    return {
        name: definition.instantiate(name, capture=capture)
        for name, definition in FORMAL_GROUPS.items()
    }


class FunctionalCoverage:
    def __init__(self, capture=True):
        self.accept = ACCEPT.instantiate("writeback_queue.accept", capture=capture)
        self.release = RELEASE.instantiate("writeback_queue.release", capture=capture)
        self.ack = ACK.instantiate("writeback_queue.ack", capture=capture)
        self.block = BLOCK.instantiate("writeback_queue.block", capture=capture)
        self.backpressure = BACKPRESSURE.instantiate(
            "writeback_queue.backpressure", capture=capture
        )
        self.concurrency = CONCURRENCY.instantiate(
            "writeback_queue.concurrency", capture=capture
        )
        self.groups = {
            "writeback_queue.accept": self.accept,
            "writeback_queue.release": self.release,
            "writeback_queue.ack": self.ack,
            "writeback_queue.block": self.block,
            "writeback_queue.backpressure": self.backpressure,
            "writeback_queue.concurrency": self.concurrency,
        }

    def sample_accept(self, req_outcome, accepted_channel=-1):
        self.accept.sample(
            {
                "req_outcome": req_outcome,
                "accepted_channel": accepted_channel,
            }
        )

    def sample_release(self, kind, channel, beats, data_order=None):
        self.release.sample(
            {
                "kind": kind,
                "channel": channel,
                "beats": beats,
                "data_order": data_order if data_order is not None else "unclassified",
            }
        )

    def sample_ack(self, hold_until_ack=None, ack_outcome=None, ack_isolation=None):
        self.ack.sample(
            {
                "hold_until_ack": hold_until_ack if hold_until_ack is not None else "not_observed",
                "ack_outcome": ack_outcome if ack_outcome is not None else "not_observed",
                "ack_isolation": ack_isolation if ack_isolation is not None else "not_observed",
            }
        )

    def sample_block(self, relation):
        self.block.sample({"relation": relation})

    def sample_backpressure(self, stall_context):
        self.backpressure.sample({"stall_context": stall_context})

    def sample_concurrency(self, outstanding, completion_channel=-1, source_behavior=None):
        self.concurrency.sample(
            {
                "outstanding": outstanding,
                "completion_channel": completion_channel,
                "source_behavior": source_behavior if source_behavior is not None else "not_observed",
            }
        )
