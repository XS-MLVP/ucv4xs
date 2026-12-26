"""Functional coverage model for LoadPipe.

Every formal cover point is sampled only after the corresponding independent
comparison succeeds.  The bracketed checkpoint IDs in each description are the
traceability links used by the ToffeeUT coverage checks.
"""
from __future__ import annotations

from toffee import Bin, CoverGroupDef, CoverPointDef


TRANSACTION_DEFINITION = CoverGroupDef(
    "lp_transaction",
    (
        CoverPointDef(
            "outcome",
            {
                "hit": Bin.values("hit"),
                "miss": Bin.values("miss"),
                "upgrade": Bin.values("upgrade"),
            },
            description="[CK-LP-FP-001, CK-LP-FP-003, CK-LP-RTL-03] 事务结果分类：命中、无匹配 miss、tag 命中但需 coherence 升级。",
        ),
        CoverPointDef(
            "way",
            {
                "none": Bin.values("none"),
                "way0": Bin.values("way0"),
                "way1": Bin.values("way1"),
                "way2": Bin.values("way2"),
                "way3": Bin.values("way3"),
            },
            description="[CK-LP-FP-003] 命中路 way_en one-hot 观察（未命中为 none）。",
        ),
        CoverPointDef(
            "mask",
            {
                "single_byte": Bin.values("single_byte"),
                "byte_range": Bin.values("byte_range"),
                "full": Bin.values("full"),
                "load128": Bin.values("load128"),
            },
            description="[CK-LP-FP-007] 普通 mask 形态与 load128 强制 16B 访问。",
        ),
        CoverPointDef(
            "conflict",
            {
                "none": Bin.values("none"),
                "bank": Bin.values("bank"),
                "rr": Bin.values("rr"),
            },
            description="[CK-LP-FP-006] bank/rr 冲突输出反映输入。",
        ),
        CoverPointDef(
            "address",
            {
                "hit": Bin.values("hit"),
                "miss": Bin.values("miss"),
            },
            description="[CK-LP-FP-002] tag/meta idx 与 miss addr/vaddr 独立地址核对。",
        ),
        CoverPointDef(
            "cmd",
            {
                "load": Bin.values("load"),
                "load_fp": Bin.values("load_fp"),
                "lr": Bin.values("lr"),
                "other": Bin.values("other"),
            },
            description="[CK-LP-FP-001, CK-LP-RTL-03] cmd 类别与权限升级路径。",
        ),
    ),
    description="LoadPipe 主数据通路事务结果、way、mask、冲突、地址与命令形态。",
)

MISS_DEFINITION = CoverGroupDef(
    "lp_miss",
    (
        CoverPointDef(
            "suppression",
            {
                "none": Bin.values("none"),
                "mshr_full": Bin.values("mshr_full"),
                "wbq_block": Bin.values("wbq_block"),
                "spec_unconfirmed": Bin.values("spec_unconfirmed"),
            },
            description="[CK-LP-FP-004, CK-LP-FP-008, CK-LP-RTL-05] miss 请求抑制来源（mshr_full/wbq/spec 未确认）。",
        ),
        CoverPointDef(
            "handled",
            {
                "accepted": Bin.values("accepted"),
                "not_handled": Bin.values("not_handled"),
            },
            description="[CK-LP-FP-004, CK-LP-FP-005] miss 请求被接收后的 handled 观察。",
        ),
        CoverPointDef(
            "specmiss",
            {
                "normal": Bin.values("normal"),
                "spec_confirmed": Bin.values("spec_confirmed"),
            },
            description="[CK-LP-FP-008, CK-LP-RTL-05] speculative miss 是否获得 grant 并置 isSpecMiss。",
        ),
        CoverPointDef(
            "kill",
            {
                "none": Bin.values("none"),
                "s1_kill": Bin.values("s1_kill"),
                "s2_kill": Bin.values("s2_kill"),
            },
            description="[CK-LP-FP-005, CK-LP-RTL-04] S1/S2 kill 形态。",
        ),
        CoverPointDef(
            "btot",
            {
                "none": Bin.values("none"),
                "btot_ok": Bin.values("btot_ok"),
                "btot_occupy_fail": Bin.values("btot_occupy_fail"),
            },
            description="[CK-LP-RTL-03] BtoT 候选与 occupy_fail 对照。",
        ),
        CoverPointDef(
            "cancel",
            {
                "none": Bin.values("none"),
                "kill": Bin.values("kill"),
                "tag_error": Bin.values("tag_error"),
                "btot_occupy_fail": Bin.values("btot_occupy_fail"),
            },
            description="[CK-LP-RTL-02, CK-LP-RTL-03, CK-LP-RTL-04] S2 cancel 来源分类。",
        ),
        CoverPointDef(
            "query_grow",
            {
                "grow0": Bin.values("grow0"),
                "grow1": Bin.values("grow1"),
            },
            description="[CK-LP-RTL-05] spec_query_req grow 编码观察。",
        ),
    ),
    description="LoadPipe miss 请求、抑制、handled、speculative grant、kill、BtoT 与取消。",
)

ECC_DEFINITION = CoverGroupDef(
    "lp_ecc",
    (
        CoverPointDef(
            "tag_ecc",
            {
                "clean": Bin.values("clean"),
                "correctable": Bin.values("correctable"),
                "uncorrectable": Bin.values("uncorrectable"),
            },
            description="[CK-LP-RTL-02] tag SECDED 码字分类（干净/单比特/双比特）。",
        ),
        CoverPointDef(
            "delayed_error",
            {
                "none": Bin.values("none"),
                "tag_correctable": Bin.values("tag_correctable"),
                "tag_uncorrectable": Bin.values("tag_uncorrectable"),
                "data_correctable": Bin.values("data_correctable"),
                "data_uncorrectable_clean": Bin.values("data_uncorrectable_clean"),
                "data_uncorrectable_dirty": Bin.values("data_uncorrectable_dirty"),
                "tl_denied": Bin.values("tl_denied"),
                "tl_corrupt": Bin.values("tl_corrupt"),
            },
            description="[CK-LP-RTL-02, CK-LP-RTL-08] S3 延迟错误、ecc_replay 与 TL 错误分类。",
        ),
        CoverPointDef(
            "evict",
            {
                "none": Bin.values("none"),
                "tag_evict": Bin.values("tag_evict"),
                "data_evict": Bin.values("data_evict"),
                "data_evict_clean_only": Bin.values("data_evict_clean_only"),
            },
            description="[CK-LP-RTL-02, CK-LP-RTL-08] tag/data evict 输出形态。",
        ),
    ),
    description="LoadPipe tag/data ECC、延迟错误与 evict。",
)

SIDE_DEFINITION = CoverGroupDef(
    "lp_side",
    (
        CoverPointDef(
            "mtrack",
            {
                "none": Bin.values("none"),
                "s0_s2": Bin.values("s0_s2"),
                "s0_only_excluded": Bin.values("s0_only_excluded"),
            },
            description="[CK-LP-RTL-06] mtrack S0/S2 更新与排除条件观察。",
        ),
        CoverPointDef(
            "addr_case",
            {
                "normal": Bin.values("normal"),
                "load128": Bin.values("load128"),
                "dup_diff": Bin.values("dup_diff"),
            },
            description="[CK-LP-RTL-07] vaddrAlias/vaddrSet 与 banked addr/addr_dup 形态。",
        ),
        CoverPointDef(
            "flags",
            {
                "none": Bin.values("none"),
                "access_hit": Bin.values("access_hit"),
                "prefetch_active": Bin.values("prefetch_active"),
                "query_resp_suppressed": Bin.values("query_resp_suppressed"),
                "instrtype3_suppressed": Bin.values("instrtype3_suppressed"),
                "kill_suppressed": Bin.values("kill_suppressed"),
            },
            description="[CK-LP-RTL-09] access/prefetch/latency flag、replace 与 counter filter 输出形态。",
        ),
    ),
    description="LoadPipe mtrack、地址字段与 flag/counter filter 副作用。",
)

PERF_DEFINITION = CoverGroupDef(
    "lp_perf",
    (
        CoverPointDef(
            "perf",
            {f"p{i}": Bin.values(f"p{i}") for i in range(7)},
            description="[CK-LP-RTL-10] perf_0..6 两拍延迟脉冲事件。",
        ),
    ),
    description="LoadPipe perf 事件脉冲。",
)

RESET_DEFINITION = CoverGroupDef(
    "lp_reset",
    (
        CoverPointDef(
            "reset_clear",
            {"cleared": Bin.values("cleared")},
            description="[CK-LP-RST-001] 复位释放后无旧请求残留检查。",
        ),
    ),
    description="LoadPipe 复位清空检查。",
)


class LoadPipeCoverage:
    def __init__(self) -> None:
        self.transaction = TRANSACTION_DEFINITION.instantiate("load_pipe.transaction")
        self.miss = MISS_DEFINITION.instantiate("load_pipe.miss")
        self.ecc = ECC_DEFINITION.instantiate("load_pipe.ecc")
        self.side = SIDE_DEFINITION.instantiate("load_pipe.side")
        self.perf = PERF_DEFINITION.instantiate("load_pipe.perf")
        self.reset = RESET_DEFINITION.instantiate("load_pipe.reset")

    def sample_transaction(
        self,
        *,
        outcome: str,
        way: str,
        mask: str,
        conflict: str,
        address: str,
        cmd: str,
    ) -> None:
        self.transaction.sample(
            {
                "outcome": outcome,
                "way": way,
                "mask": mask,
                "conflict": conflict,
                "address": address,
                "cmd": cmd,
            },
            details=False,
        )

    def sample_miss(
        self,
        *,
        suppression: str,
        handled: str,
        specmiss: str,
        kill: str,
        btot: str,
        cancel: str,
        query_grow: str,
    ) -> None:
        self.miss.sample(
            {
                "suppression": suppression,
                "handled": handled,
                "specmiss": specmiss,
                "kill": kill,
                "btot": btot,
                "cancel": cancel,
                "query_grow": query_grow,
            },
            details=False,
        )

    def sample_ecc(self, *, tag_ecc: str, delayed_error: str, evict: str) -> None:
        self.ecc.sample(
            {"tag_ecc": tag_ecc, "delayed_error": delayed_error, "evict": evict},
            details=False,
        )

    def sample_side(
        self,
        *,
        mtrack: str,
        addr_case: str,
        flags: str,
    ) -> None:
        self.side.sample(
            {"mtrack": mtrack, "addr_case": addr_case, "flags": flags},
            details=False,
        )

    def sample_perf(self, event: str) -> None:
        self.perf.sample({"perf": event}, details=False)

    def sample_reset(self) -> None:
        self.reset.sample({"reset_clear": "cleared"}, details=False)
