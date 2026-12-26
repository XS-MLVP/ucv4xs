"""Functional coverage definitions for the MissQueue DUT.

The seven formal groups follow the design specification:
miss_queue.alloc, miss_queue.merge, miss_queue.refill, miss_queue.release,
miss_queue.block, miss_queue.cmo, and miss_queue.store_flag.  Definitions
declare what is counted and which checkpoint each point belongs to; the later
environment supplies real transaction snapshots to the sample methods.
"""
from __future__ import annotations

from toffee import Bin, CoverGroupDef, CoverPointDef, CrossDef


ALLOC_DEFINITION = CoverGroupDef(
    "mq_alloc",
    (
        CoverPointDef(
            "kind",
            {
                "load": Bin.values("load"),
                "store": Bin.values("store"),
                "amo": Bin.values("amo"),
            },
            description="[CK-ALLOC, CK-STORE, CK-AMO] 已接受查询请求的类别（load/store/AMO）。",
        ),
        CoverPointDef(
            "store_mode",
            {
                "none": Bin.values("none"),
                "partial": Bin.values("partial"),
                "full_overwrite": Bin.values("full_overwrite"),
                "full_mask": Bin.values("full_mask"),
            },
            description="[CK-STORE] store 请求权限模式：非 store 为 none，部分写/整行覆盖/全 1 mask 分桶。",
        ),
        CoverPointDef(
            "amo_mode",
            {
                "none": Bin.values("none"),
                "amo": Bin.values("amo"),
            },
            description="[CK-AMO] AMO 请求类别的接受分布。",
        ),
        CoverPointDef(
            "btot",
            {
                "normal": Bin.values("normal"),
                "btot": Bin.values("btot"),
            },
            description="[CK-AMO] isBtoT 标志取值（BtoT occupy_way 透传场景）。",
        ),
        CoverPointDef(
            "channel",
            {"0": Bin.values(0), "1": Bin.values(1)},
            description="[CK-CHANNEL, CK-ALLOC] Acquire 块地址 bit6 选择的 L2 通道。",
        ),
        CoverPointDef(
            "port",
            {
                "0": Bin.values(0),
                "1": Bin.values(1),
                "2": Bin.values(2),
                "3": Bin.values(3),
            },
            description="[CK-ALLOC] 接受请求的 queryMQ 端口。",
        ),
    ),
    (
        CrossDef(
            "kind_x_channel",
            ("kind", "channel"),
            description="[CK-ALLOC, CK-CHANNEL] miss 类别 × L2 通道。",
        ),
    ),
    description="MSHR 分配、Acquire 路由与 store/AMO 请求类别；采样于 queryMQ ready 接受沿的不可变请求快照。",
)


MERGE_DEFINITION = CoverGroupDef(
    "mq_merge",
    (
        CoverPointDef(
            "window",
            {
                "before_grant": Bin.values("before_grant"),
                "after_grant": Bin.values("after_grant"),
            },
            description="[CK-MERGE] 合并判定发生的 refill 窗口（首拍前/首拍后）。",
        ),
        CoverPointDef(
            "alias",
            {
                "match": Bin.values("match"),
                "mismatch": Bin.values("mismatch"),
            },
            description="[CK-MERGE] 后续请求与已有 entry 的 vaddrAlias 一致性。",
        ),
        CoverPointDef(
            "result",
            {
                "accepted": Bin.values("accepted"),
                "rejected": Bin.values("rejected"),
            },
            description="[CK-MERGE] 合并请求在 queryMQ ready 上的接受或拒绝结果。",
        ),
        CoverPointDef(
            "merge_port",
            {
                "single": Bin.values("single"),
                "multi": Bin.values("multi"),
            },
            description="[CK-MERGE] 合并请求处于单口流程或同拍多口流程。",
        ),
        CoverPointDef(
            "store_merge_stage",
            {
                "non_store": Bin.values("non_store"),
                "accepted": Bin.values("accepted"),
                "refill_compared": Bin.values("refill_compared"),
                "install_compared": Bin.values("install_compared"),
            },
            description="[CK-STORE-MERGE] 第二笔部分 store 合并受理、refill_info 比较与安装字段比较的到达阶段。",
        ),
    ),
    (
        CrossDef(
            "window_x_alias",
            ("window", "alias"),
            description="[CK-MERGE] 合并窗口 × alias 一致性。",
        ),
    ),
    description="MSHR 合并窗口、alias、拒绝与 store 合并阶段；采样于合并沿与 refill/安装比较快照。",
)


REFILL_DEFINITION = CoverGroupDef(
    "mq_refill",
    (
        CoverPointDef(
            "beats",
            {"two_beats": Bin.values("two_beats")},
            description="[CK-REFILL] 64B 行由两个顺序 32B GrantData beat 拼成。",
        ),
        CoverPointDef(
            "install",
            {"mainpipe": Bin.values("mainpipe")},
            description="[CK-REFILL] 第二拍后向 MainPipe 发起匹配 miss_id 的 line install 请求。",
        ),
        CoverPointDef(
            "error",
            {
                "clean": Bin.values("clean"),
                "denied": Bin.values("denied"),
                "corrupt": Bin.values("corrupt"),
                "denied_and_corrupt": Bin.values("denied_and_corrupt"),
            },
            description="[CK-REFILL-ERR] refill_info 上报的错误类别（无错误/denied/corrupt/两拍累积）。",
        ),
    ),
    (
        CrossDef(
            "beats_x_error",
            ("beats", "error"),
            description="[CK-REFILL, CK-REFILL-ERR] 两拍拼行 × refill 错误类别。",
        ),
    ),
    description="refill 拼行、安装与错误累积；采样于第二拍与 s2 匹配的 refill_info 比较快照。",
)


RELEASE_DEFINITION = CoverGroupDef(
    "mq_release",
    (
        CoverPointDef(
            "finish",
            {
                "not_observed": Bin.values("not_observed"),
                "sent": Bin.values("sent"),
            },
            description="[CK-FINISH] 对应 L2 通道上观察到的 Finish 握手状态。",
        ),
        CoverPointDef(
            "finish_channel",
            {
                "not_observed": Bin.values("not_observed"),
                "0": Bin.values(0),
                "1": Bin.values(1),
            },
            description="[CK-FINISH] 回发 Finish 的 L2 通道。",
        ),
        CoverPointDef(
            "reuse",
            {
                "not_reused": Bin.values("not_reused"),
                "slot0": Bin.values("slot0"),
                "slot1": Bin.values("slot1"),
                "middle": Bin.values("middle"),
                "slot15": Bin.values("slot15"),
            },
            description="[CK-RELEASE] 释放后槽位复用编号范围（id0/id1/中间/id15）。",
        ),
        CoverPointDef(
            "release_guard",
            {
                "not_observed": Bin.values("not_observed"),
                "missing_finish": Bin.values("missing_finish"),
                "missing_ack": Bin.values("missing_ack"),
                "missing_s3": Bin.values("missing_s3"),
                "complete": Bin.values("complete"),
            },
            description="[CK-RELEASE] 释放三条件组合（缺 Finish/缺 ack/缺 s3/全部满足）。",
        ),
        CoverPointDef(
            "full_state",
            {
                "not_observed": Bin.values("not_observed"),
                "empty": Bin.values("empty"),
                "partial": Bin.values("partial"),
                "full16": Bin.values("full16"),
            },
            description="[CK-FULL] 16 项 MSHR 占用状态（空闲/部分/全满）。",
        ),
        CoverPointDef(
            "full_reject",
            {
                "not_observed": Bin.values("not_observed"),
                "rejected": Bin.values("rejected"),
            },
            description="[CK-FULL] 满状态第 17 笔合法请求在 queryMQ ready 被拒绝的观察。",
        ),
    ),
    (),
    description="Finish、释放条件、槽位复用与满状态标志；采样于实际握手、状态变化与后续分配快照。",
)


BLOCK_DEFINITION = CoverGroupDef(
    "mq_block",
    (
        CoverPointDef(
            "probe",
            {
                "not_observed": Bin.values("not_observed"),
                "hit": Bin.values("hit"),
                "miss": Bin.values("miss"),
            },
            description="[CK-BLOCK] probe 与独立在途块/alias 表的匹配结果。",
        ),
        CoverPointDef(
            "replace",
            {
                "not_observed": Bin.values("not_observed"),
                "hit": Bin.values("hit"),
                "miss": Bin.values("miss"),
            },
            description="[CK-BLOCK] replace 与独立在途块/alias 表的匹配结果。",
        ),
        CoverPointDef(
            "timing",
            {
                "not_observed": Bin.values("not_observed"),
                "before_last_beat": Bin.values("before_last_beat"),
                "after_last_beat": Bin.values("after_last_beat"),
                "no_entry": Bin.values("no_entry"),
            },
            description="[CK-BLOCK] probe/replace 采样时机（最后 beat 前/后/无在途 entry）。",
        ),
        CoverPointDef(
            "wbq",
            {
                "not_observed": Bin.values("not_observed"),
                "blocked": Bin.values("blocked"),
                "unblocked": Bin.values("unblocked"),
            },
            description="[CK-WBQ] 对应 queryMQ 口 wbq 反压输入状态。",
        ),
        CoverPointDef(
            "wbq_phase",
            {
                "not_observed": Bin.values("not_observed"),
                "held": Bin.values("held"),
                "released": Bin.values("released"),
            },
            description="[CK-WBQ] wbq 反压保持期间与解除后重试阶段。",
        ),
        CoverPointDef(
            "store_block",
            {
                "not_observed": Bin.values("not_observed"),
                "match": Bin.values("match"),
                "nomatch": Bin.values("nomatch"),
                "valid0": Bin.values("valid0"),
            },
            description="[CK-STORE-BLOCK] store_block 查询结果域（同块匹配/异块无匹配/valid=0）。",
        ),
    ),
    (),
    description="probe/replace/store_block 阻塞与 wbq 反压；采样于公开阻塞输出与 queryMQ ready 的实测快照。",
)


CMO_DEFINITION = CoverGroupDef(
    "mq_cmo",
    (
        CoverPointDef(
            "opcode",
            {
                "clean": Bin.values("clean"),
                "flush": Bin.values("flush"),
                "inval": Bin.values("inval"),
            },
            description="[CK-CMO] CMO opcode 0/1/2 映射到 A 通道 opcode 12/13/14。",
        ),
        CoverPointDef(
            "channel",
            {"0": Bin.values(0), "1": Bin.values(1)},
            description="[CK-CMO] CMO 按块地址 bit6 选择 L2 通道 0/1。",
        ),
        CoverPointDef(
            "resp",
            {
                "pending": Bin.values("pending"),
                "ok": Bin.values("ok"),
                "denied": Bin.values("denied"),
                "corrupt": Bin.values("corrupt"),
            },
            description="[CK-CMO] CBOAck 注入结果域：请求阶段未响应或 ok/denied/corrupt。",
        ),
        CoverPointDef(
            "next_request",
            {
                "not_observed": Bin.values("not_observed"),
                "accepted_after_resp": Bin.values("accepted_after_resp"),
            },
            description="[CK-CMO] 上次响应完成后下一笔 CMO 的再次接受观察。",
        ),
    ),
    (
        CrossDef(
            "opcode_x_resp",
            ("opcode", "resp"),
            description="[CK-CMO] CMO opcode × 响应结果域。",
        ),
        CrossDef(
            "opcode_x_channel",
            ("opcode", "channel"),
            description="[CK-CMO] CMO opcode × L2 通道。",
        ),
    ),
    description="CMO 映射、通道选择与响应回传；采样于 io_cmo_req 接受沿、CBOAck 响应快照与后续 CMO 接受沿。",
)


STORE_FLAG_DEFINITION = CoverGroupDef(
    "mq_store_flag",
    (
        CoverPointDef(
            "state",
            {"empty": Bin.values("empty"), "pending": Bin.values("pending")},
            description="[CK-STORE-FLAG] io_mshr_store_empty 在无 store miss 时为 1、存在 store miss 时为 0。",
        ),
    ),
    (),
    description="store miss 占用标志；采样于分配、refill 与释放后的实际状态观察点。",
)


def miss_kind(cmd: int, full_overwrite: bool) -> str:
    amo_cmds = {4, 8, 9, 10, 11, 12, 13, 14, 15, 24, 26, 27, 28, 29}
    if cmd in amo_cmds:
        return "amo"
    if cmd in (1, 17):
        return "store"
    return "load"


def store_mode(cmd: int, full_overwrite: bool, store_mask: int) -> str:
    if cmd not in (1, 17):
        return "none"
    if store_mask == (1 << 64) - 1:
        return "full_mask"
    if full_overwrite:
        return "full_overwrite"
    return "partial"


def alloc_sample_fields(cmd: int, full_overwrite: bool, store_mask: int,
                        is_btot: bool, channel: int, port: int) -> dict:
    kind = miss_kind(cmd, full_overwrite)
    return {
        "kind": kind,
        "store_mode": store_mode(cmd, full_overwrite, store_mask),
        "amo_mode": "amo" if kind == "amo" else "none",
        "btot": "btot" if is_btot else "normal",
        "channel": channel,
        "port": port,
    }


class MissQueueCoverage:
    """Formal functional coverage groups and their transaction sample paths."""

    def __init__(self) -> None:
        self.alloc = ALLOC_DEFINITION.instantiate("miss_queue.alloc")
        self.merge = MERGE_DEFINITION.instantiate("miss_queue.merge")
        self.refill = REFILL_DEFINITION.instantiate("miss_queue.refill")
        self.release = RELEASE_DEFINITION.instantiate("miss_queue.release")
        self.block = BLOCK_DEFINITION.instantiate("miss_queue.block")
        self.cmo = CMO_DEFINITION.instantiate("miss_queue.cmo")
        self.store_flag = STORE_FLAG_DEFINITION.instantiate("miss_queue.store_flag")

    def sample_alloc(self, cmd: int, full_overwrite: bool, store_mask: int,
                     is_btot: bool, channel: int, port: int) -> None:
        self.alloc.sample(
            alloc_sample_fields(
                cmd, full_overwrite, store_mask, is_btot, channel, port
            ),
            details=False,
        )

    def sample_merge(self, before_grant: bool, alias_match: bool,
                     accepted: bool, multi_port: bool = False,
                     store_merge_stage: str = "non_store") -> None:
        self.merge.sample(
            {
                "window": "before_grant" if before_grant else "after_grant",
                "alias": "match" if alias_match else "mismatch",
                "result": "accepted" if accepted else "rejected",
                "merge_port": "multi" if multi_port else "single",
                "store_merge_stage": store_merge_stage,
            },
            details=False,
        )

    def sample_refill(self, error: str = "clean") -> None:
        self.refill.sample(
            {"beats": "two_beats", "install": "mainpipe", "error": error},
            details=False,
        )

    def sample_finish(self, channel: int) -> None:
        self.release.sample(
            {
                "finish": "sent",
                "finish_channel": channel,
                "reuse": "not_reused",
                "release_guard": "not_observed",
                "full_state": "not_observed",
                "full_reject": "not_observed",
            },
            details=False,
        )

    def sample_release(self, released_id: int | None,
                       guard: str = "not_observed",
                       full_state: str = "not_observed") -> None:
        if released_id is None:
            reuse = "not_reused"
        elif released_id == 0:
            reuse = "slot0"
        elif released_id == 1:
            reuse = "slot1"
        elif released_id == 15:
            reuse = "slot15"
        else:
            reuse = "middle"
        self.release.sample(
            {
                "finish": "not_observed",
                "finish_channel": "not_observed",
                "reuse": reuse,
                "release_guard": guard,
                "full_state": full_state,
                "full_reject": "not_observed",
            },
            details=False,
        )

    def sample_full(self, occupied: int) -> None:
        state = "empty" if occupied == 0 else "full16" if occupied >= 16 else "partial"
        self.release.sample(
            {
                "finish": "not_observed",
                "finish_channel": "not_observed",
                "reuse": "not_reused",
                "release_guard": "not_observed",
                "full_state": state,
                "full_reject": "not_observed",
            },
            details=False,
        )

    def sample_full_reject(self) -> None:
        self.release.sample(
            {
                "finish": "not_observed",
                "finish_channel": "not_observed",
                "reuse": "not_reused",
                "release_guard": "not_observed",
                "full_state": "full16",
                "full_reject": "rejected",
            },
            details=False,
        )

    def sample_probe_replace(self, probe_hit: bool, replace_hit: bool,
                             timing: str) -> None:
        self.block.sample(
            {
                "probe": "hit" if probe_hit else "miss",
                "replace": "hit" if replace_hit else "miss",
                "timing": timing,
                "wbq": "not_observed",
                "wbq_phase": "not_observed",
                "store_block": "not_observed",
            },
            details=False,
        )

    def sample_wbq(self, blocked: bool, held: bool) -> None:
        self.block.sample(
            {
                "probe": "not_observed",
                "replace": "not_observed",
                "timing": "not_observed",
                "wbq": "blocked" if blocked else "unblocked",
                "wbq_phase": "held" if held else "released",
                "store_block": "not_observed",
            },
            details=False,
        )

    def sample_store_block(self, result: str) -> None:
        self.block.sample(
            {
                "probe": "not_observed",
                "replace": "not_observed",
                "timing": "not_observed",
                "wbq": "not_observed",
                "wbq_phase": "not_observed",
                "store_block": result,
            },
            details=False,
        )

    def sample_cmo_request(self, opcode: int, channel: int) -> None:
        name = {0: "clean", 1: "flush", 2: "inval"}.get(opcode, "clean")
        self.cmo.sample(
            {
                "opcode": name,
                "channel": channel,
                "resp": "pending",
                "next_request": "not_observed",
            },
            details=False,
        )

    def sample_cmo_response(self, opcode: int, channel: int, resp: str,
                            next_accepted: bool = False) -> None:
        name = {0: "clean", 1: "flush", 2: "inval"}.get(opcode, "clean")
        self.cmo.sample(
            {
                "opcode": name,
                "channel": channel,
                "resp": resp,
                "next_request": "accepted_after_resp" if next_accepted else "not_observed",
            },
            details=False,
        )

    def sample_store_flag(self, empty: bool) -> None:
        self.store_flag.sample(
            {"state": "empty" if empty else "pending"},
            details=False,
        )
