"""Functional coverage groups for MainPipe verification.

Each formal group is sampled from immutable transaction snapshots only after
the corresponding behaviour comparison has succeeded.  Description prefixes
declare the linked design checkpoints (CK-MP-xxx).
"""

from toffee import Bin, CoverGroupDef, CoverPointDef

STORE = CoverGroupDef(
    "store",
    (
        CoverPointDef(
            "outcome",
            {
                "hit": Bin.values("hit"),
                "miss": Bin.values("miss"),
                "replay": Bin.values("replay"),
            },
            description="[CK-MP-001, CK-MP-003, CK-MP-004] store 命中/miss/replay 比较结果",
        ),
        CoverPointDef(
            "mask_shape",
            {
                "full_bank": Bin.values("full_bank"),
                "partial_bank": Bin.values("partial_bank"),
                "full_line": Bin.values("full_line"),
            },
            description="[CK-MP-002] store 掩码形态（整 bank/部分 bank/整行）",
        ),
        CoverPointDef(
            "coh_update",
            {
                "unchanged": Bin.values("unchanged"),
                "to_dirty": Bin.values("to_dirty"),
            },
            description="[CK-MP-001] store 命中后 coh 是否变化",
        ),
        CoverPointDef(
            "btot",
            {
                "grow": Bin.values("grow"),
                "blocked": Bin.values("blocked"),
            },
            description="[CK-MP-015] Branch→Trunk 增长与阻塞",
        ),
        CoverPointDef(
            "same_set",
            {"skid": Bin.values("skid")},
            description="[CK-MP-018] 同 set 背靠背 store 的 skid 反压",
        ),
    ),
)

ATOMIC = CoverGroupDef(
    "atomic",
    (
        CoverPointDef(
            "amo_op",
            {
                "swap": Bin.values("swap"),
                "add": Bin.values("add"),
            },
            description="[CK-MP-005] AMO 命中读改写操作",
        ),
        CoverPointDef(
            "outcome",
            {
                "hit_resp": Bin.values("hit_resp"),
                "miss_accepted": Bin.values("miss_accepted"),
                "replay": Bin.values("replay"),
                "refill_done": Bin.values("refill_done"),
            },
            description="[CK-MP-005, CK-MP-006] AMO 响应/重放/refill 完成",
        ),
    ),
)

AMO_CAS = CoverGroupDef(
    "amo_cas",
    (
        CoverPointDef(
            "width",
            {
                "b": Bin.values("b"),
                "h": Bin.values("h"),
                "w": Bin.values("w"),
                "d": Bin.values("d"),
                "q": Bin.values("q"),
            },
            description="[CK-MP-014] AMOCAS 宽度",
        ),
        CoverPointDef(
            "result",
            {
                "match": Bin.values("match"),
                "mismatch": Bin.values("mismatch"),
            },
            description="[CK-MP-014] AMOCAS 比较相等/不等",
        ),
    ),
)

PROBE = CoverGroupDef(
    "probe",
    (
        CoverPointDef(
            "outcome",
            {
                "hit": Bin.values("hit"),
                "miss": Bin.values("miss"),
            },
            description="[CK-MP-007, CK-MP-008] probe 命中/miss",
        ),
        CoverPointDef(
            "param",
            {
                "toT": Bin.values("toT"),
                "toB": Bin.values("toB"),
                "toN": Bin.values("toN"),
            },
            description="[CK-MP-007] probe 权限降级参数",
        ),
        CoverPointDef(
            "has_data",
            {"no": Bin.values("no"), "yes": Bin.values("yes")},
            description="[CK-MP-007] probe 写回是否携带数据",
        ),
        CoverPointDef(
            "local_evict",
            {
                "data": Bin.values("data"),
                "tag": Bin.values("tag"),
            },
            description="[CK-MP-019] local_evict data/tag 候选域",
        ),
        CoverPointDef(
            "local_evict_way",
            {
                "selected": Bin.values("selected"),
                "cancelled": Bin.values("cancelled"),
                "clean_only_error": Bin.values("clean_only_error"),
            },
            description="[CK-MP-020] local_evict 指定 way 选择与 clean_only 错误取消",
        ),
        CoverPointDef(
            "local_evict_done",
            {
                "coh0_direct": Bin.values("coh0_direct"),
                "wb_wait": Bin.values("wb_wait"),
                "wb_release": Bin.values("wb_release"),
            },
            description="[CK-MP-021] local_evict 完成/写回背压",
        ),
    ),
)

REFILL = CoverGroupDef(
    "refill",
    (
        CoverPointDef(
            "source_kind",
            {
                "load": Bin.values("load"),
                "store": Bin.values("store"),
            },
            description="[CK-MP-009] refill 安装来源 load/store",
        ),
        CoverPointDef(
            "error_kind",
            {
                "none": Bin.values("none"),
                "denied": Bin.values("denied"),
                "corrupt": Bin.values("corrupt"),
                "both": Bin.values("both"),
            },
            description="[CK-MP-010] refill 错误标记组合",
        ),
        CoverPointDef(
            "clear_error",
            {"clear": Bin.values("clear")},
            description="[CK-MP-010] 无错误 refill 清零 error flag",
        ),
    ),
)

PREFETCH = CoverGroupDef(
    "prefetch",
    (
        CoverPointDef(
            "outcome",
            {
                "hit": Bin.values("hit"),
                "miss": Bin.values("miss"),
            },
            description="[CK-MP-011] prefetch 命中/miss",
        ),
        CoverPointDef(
            "pf_source",
            {
                "s0": Bin.values(0),
                "s1": Bin.values(1),
                "s2": Bin.values(2),
                "s3": Bin.values(3),
                "s4": Bin.values(4),
                "s5": Bin.values(5),
                "s6": Bin.values(6),
                "s7": Bin.values(7),
            },
            description="[CK-MP-011] prefetch 来源编号 refill flag",
        ),
        CoverPointDef(
            "access_flag",
            {"written": Bin.values("written")},
            description="[CK-MP-011] prefetch 命中/refill 写 access flag",
        ),
    ),
)

REFILL_EVICT = CoverGroupDef(
    "refill_evict",
    (
        CoverPointDef(
            "victim",
            {
                "nothing": Bin.values("nothing"),
                "non_nothing": Bin.values("non_nothing"),
            },
            description="[CK-MP-012] refill/replace 时 victim 状态与 way 选择",
        ),
        CoverPointDef(
            "way_en",
            {
                "w0": Bin.values("w0"),
                "w1": Bin.values("w1"),
                "w2": Bin.values("w2"),
                "w3": Bin.values("w3"),
            },
            description="[CK-MP-012] refill/tag/data/meta 写的 one-hot way",
        ),
    ),
)

FLAG_ERROR = CoverGroupDef(
    "flag_error",
    (
        CoverPointDef(
            "error_kind",
            {
                "extra_denied": Bin.values("extra_denied"),
                "extra_corrupt": Bin.values("extra_corrupt"),
            },
            description="[CK-MP-016] extra_meta 错误上报且正常完成",
        ),
    ),
)

ECC = CoverGroupDef(
    "ecc",
    (
        CoverPointDef(
            "ecc_kind",
            {
                "tag": Bin.values("tag"),
                "data": Bin.values("data"),
            },
            description="[CK-MP-017] tag/data ECC 错误上报",
        ),
        CoverPointDef(
            "corrupt_wb",
            {"corrupt": Bin.values("corrupt")},
            description="[CK-MP-017] ECC 错误写回 corrupt 标记",
        ),
    ),
)

LRSC = CoverGroupDef(
    "lrsc",
    (
        CoverPointDef(
            "op",
            {
                "lr": Bin.values("lr"),
                "sc_ok": Bin.values("sc_ok"),
                "sc_fail": Bin.values("sc_fail"),
            },
            description="[CK-MP-013] LR/SC 保留集建立、成功写回与失败响应",
        ),
    ),
)

ADDRESS = CoverGroupDef(
    "address",
    (
        CoverPointDef(
            "set_class",
            {
                "zero": Bin.values("zero"),
                "low": Bin.values("low"),
                "high": Bin.values("high"),
                "max": Bin.values("max"),
            },
            description="[CK-MP-012] set 0/低位/高位/255 地址索引",
        ),
        CoverPointDef(
            "way",
            {
                "w0": Bin.values(0),
                "w1": Bin.values(1),
                "w2": Bin.values(2),
                "w3": Bin.values(3),
            },
            description="[CK-MP-012] way 0..3 选择",
        ),
    ),
)

STORE_GROUP = STORE.instantiate("main_pipe.store")
ATOMIC_GROUP = ATOMIC.instantiate("main_pipe.atomic")
AMO_CAS_GROUP = AMO_CAS.instantiate("main_pipe.amo_cas")
PROBE_GROUP = PROBE.instantiate("main_pipe.probe")
REFILL_GROUP = REFILL.instantiate("main_pipe.refill")
PREFETCH_GROUP = PREFETCH.instantiate("main_pipe.prefetch")
REFILL_EVICT_GROUP = REFILL_EVICT.instantiate("main_pipe.refill_evict")
FLAG_ERROR_GROUP = FLAG_ERROR.instantiate("main_pipe.flag_error")
ECC_GROUP = ECC.instantiate("main_pipe.ecc")
LRSC_GROUP = LRSC.instantiate("main_pipe.lrsc")
ADDRESS_GROUP = ADDRESS.instantiate("main_pipe.address")

FORMAL_GROUPS = {
    "main_pipe.store": STORE_GROUP,
    "main_pipe.atomic": ATOMIC_GROUP,
    "main_pipe.amo_cas": AMO_CAS_GROUP,
    "main_pipe.probe": PROBE_GROUP,
    "main_pipe.refill": REFILL_GROUP,
    "main_pipe.prefetch": PREFETCH_GROUP,
    "main_pipe.refill_evict": REFILL_EVICT_GROUP,
    "main_pipe.flag_error": FLAG_ERROR_GROUP,
    "main_pipe.ecc": ECC_GROUP,
    "main_pipe.lrsc": LRSC_GROUP,
    "main_pipe.address": ADDRESS_GROUP,
}


_GROUP_POINTS = {
    "main_pipe.store": ("outcome", "mask_shape", "coh_update", "btot", "same_set"),
    "main_pipe.atomic": ("amo_op", "outcome"),
    "main_pipe.amo_cas": ("width", "result"),
    "main_pipe.probe": ("outcome", "param", "has_data", "local_evict", "local_evict_way", "local_evict_done"),
    "main_pipe.refill": ("source_kind", "error_kind", "clear_error"),
    "main_pipe.prefetch": ("outcome", "pf_source", "access_flag"),
    "main_pipe.refill_evict": ("victim", "way_en"),
    "main_pipe.flag_error": ("error_kind",),
    "main_pipe.ecc": ("ecc_kind", "corrupt_wb"),
    "main_pipe.lrsc": ("op",),
    "main_pipe.address": ("set_class", "way"),
}


def sample_checked(group_name: str, sample: dict) -> None:
    """Sample a formal group after the caller has completed its comparison.

    Points not relevant to the exercised behaviour are filled with an
    unmatched sentinel so they are not counted as hits.
    """
    if group_name not in _GROUP_POINTS:
        raise KeyError(f"unknown coverage group: {group_name}")
    full = {name: "__unmatched__" for name in _GROUP_POINTS[group_name]}
    full.update(sample)
    if group_name == "main_pipe.store":
        STORE_GROUP.sample(full)
    elif group_name == "main_pipe.atomic":
        ATOMIC_GROUP.sample(full)
    elif group_name == "main_pipe.amo_cas":
        AMO_CAS_GROUP.sample(full)
    elif group_name == "main_pipe.probe":
        PROBE_GROUP.sample(full)
    elif group_name == "main_pipe.refill":
        REFILL_GROUP.sample(full)
    elif group_name == "main_pipe.prefetch":
        PREFETCH_GROUP.sample(full)
    elif group_name == "main_pipe.refill_evict":
        REFILL_EVICT_GROUP.sample(full)
    elif group_name == "main_pipe.flag_error":
        FLAG_ERROR_GROUP.sample(full)
    elif group_name == "main_pipe.ecc":
        ECC_GROUP.sample(full)
    elif group_name == "main_pipe.lrsc":
        LRSC_GROUP.sample(full)
    elif group_name == "main_pipe.address":
        ADDRESS_GROUP.sample(full)
