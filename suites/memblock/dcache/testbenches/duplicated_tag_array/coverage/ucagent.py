from toffee import Bin, CoverGroupDef, CoverPointDef, CrossDef


def way_mask_kind(way_en):
    mask = way_en & 0xF
    count = mask.bit_count()
    if count == 0:
        return 4
    if count == 1:
        return 0
    if count == 2:
        return 1
    if count == 3:
        return 2
    return 3


def tag_kind(tag):
    value = tag & 0xFFFFFFFFF
    if value == 0:
        return 0
    if value.bit_count() == 1:
        return 1
    if value.bit_count() <= 16:
        return 2
    return 3


def set_region(idx):
    if idx == 0:
        return 0
    if idx == 255:
        return 4
    if idx < 64:
        return 1
    if idx < 128:
        return 2
    return 3


def payload_kind(payload):
    value = payload & ((1 << 86) - 1)
    if value == 0:
        return 0
    alternating = int("55" * 11, 16) & ((1 << 86) - 1)
    if value == alternating or value == (alternating ^ ((1 << 86) - 1)):
        return 1
    return 2


DTA_RESET_DEF = CoverGroupDef(
    "dta_reset",
    (
        CoverPointDef(
            "phase",
            {"during_sweep": Bin.values(0), "post_sweep": Bin.values(1)},
            description="[CK-RESET] 复位扫描阶段：扫描进行中或扫描完成后",
        ),
        CoverPointDef(
            "ready",
            {"blocked": Bin.values(0), "ready": Bin.values(1)},
            description="[CK-RESET] io_read_3_ready 在扫描阻塞与扫描后可读状态",
        ),
    ),
    description="[CK-RESET] 复位 256 拍扫描清零与读阻塞覆盖组",
)

DTA_READ_DEF = CoverGroupDef(
    "dta_read",
    (
        CoverPointDef(
            "port",
            {"port0": Bin.values(0), "port1": Bin.values(1), "port2": Bin.values(2), "port3": Bin.values(3)},
            description="[CK-READ-CONSIST, CK-RW-CONFLICT] 合法读响应拍采样的读端口",
        ),
        CoverPointDef(
            "way",
            {"way0": Bin.values(0), "way1": Bin.values(1), "way2": Bin.values(2), "way3": Bin.values(3)},
            description="[CK-READ-CONSIST, CK-WRITE-VISIBILITY] 合法读响应中检查的 way",
        ),
        CoverPointDef(
            "set_region",
            {
                "set0": Bin.values(0),
                "low": Bin.values(1),
                "mid": Bin.values(2),
                "high": Bin.values(3),
                "set255": Bin.values(4),
            },
            description="[CK-SET-INDEP] 读/写 set 的边界与区间类别",
        ),
        CoverPointDef(
            "read_mode",
            {
                "single_port": Bin.values(0),
                "same_cycle_same_set": Bin.values(1),
                "same_cycle_diff_set": Bin.values(2),
            },
            description="[CK-READ-CONSIST] 仅在合法读响应拍采样单端口读、同拍多端口同 set 与同拍不同 set 读；比较位置 CK-READ-CONSIST",
        ),
    ),
    (
        CrossDef(
            "port_x_way",
            ("port", "way"),
            description="[CK-READ-CONSIST, CK-WRITE-VISIBILITY] 合法读响应拍的端口×way 交叉；比较位置 CK-READ-CONSIST/CK-WRITE-VISIBILITY",
        ),
    ),
    description="[CK-READ-CONSIST, CK-SET-INDEP] 四副本读一致与 set 独立寻址覆盖组",
)

DTA_WRITE_DEF = CoverGroupDef(
    "dta_write",
    (
        CoverPointDef(
            "way_mask_kind",
            {
                "single": Bin.values(0),
                "double": Bin.values(1),
                "triple": Bin.values(2),
                "full": Bin.values(3),
                "zero": Bin.values(4),
            },
            description="[CK-WAY-MASK] 写请求 way_en 的单/双/三/全/零掩码类别",
        ),
        CoverPointDef(
            "tag_kind",
            {
                "zero": Bin.values(0),
                "single_bit": Bin.values(1),
                "multi_bit": Bin.values(2),
                "dense": Bin.values(3),
            },
            description="[CK-ECC] 写入 tag 的零/单 bit/多 bit/稠密形态",
        ),
        CoverPointDef(
            "set_region",
            {
                "set0": Bin.values(0),
                "low": Bin.values(1),
                "mid": Bin.values(2),
                "high": Bin.values(3),
                "set255": Bin.values(4),
            },
            description="[CK-SET-INDEP] 写 set 的边界与区间类别",
        ),
        CoverPointDef(
            "write_sequence",
            {"single": Bin.values(0), "consecutive_diff_way": Bin.values(1)},
            description="[CK-WRITE-VISIBILITY] 单次写与连续写不同 way 的写后可见性序列",
        ),
    ),
    description="[CK-WAY-MASK, CK-ECC, CK-WRITE-VISIBILITY] 写掩码、SECDED 与写后读可见性覆盖组",
)

DTA_CONFLICT_DEF = CoverGroupDef(
    "dta_conflict",
    (
        CoverPointDef(
            "op_kind",
            {
                "read_only": Bin.values(0),
                "write_only": Bin.values(1),
                "conflict_same_set": Bin.values(2),
                "conflict_diff_set": Bin.values(3),
                "back_to_back_read": Bin.values(4),
                "write_then_read": Bin.values(5),
            },
            description="[CK-RW-CONFLICT, CK-WRITE-VISIBILITY] 读写操作、同/不同 set 冲突、背靠背读与写后读",
        ),
        CoverPointDef(
            "dft_mode",
            {"functional_const_zero": Bin.values(0)},
            description="[CK-MBIST-CONCURRENCY] 功能模式下 sigFromSrams_* 固定常量 0 的读写路径",
        ),
    ),
    description="[CK-RW-CONFLICT, CK-WRITE-VISIBILITY, CK-MBIST-CONCURRENCY] 单端口冲突与功能模式边界覆盖组",
)

DTA_MBIST_DEF = CoverGroupDef(
    "dta_mbist",
    (
        CoverPointDef(
            "array_id",
            {f"array_{idx}": Bin.values(0x20 + idx) for idx in range(8)},
            description="[CK-MBIST] MBIST 合法选中 array 0x20..0x27 的 8 个 bank",
        ),
        CoverPointDef(
            "op",
            {"read": Bin.values(0), "write": Bin.values(1)},
            description="[CK-MBIST, CK-MBIST-PIPE] MBIST 读/写操作",
        ),
        CoverPointDef(
            "wmask",
            {"mask0": Bin.values(0), "mask1": Bin.values(1), "mask2": Bin.values(2), "mask3": Bin.values(3)},
            description="[CK-MBIST] MBIST 写 2-bit 字节掩码类别",
        ),
        CoverPointDef(
            "payload_kind",
            {"zero": Bin.values(0), "alternating": Bin.values(1), "dense": Bin.values(2)},
            description="[CK-MBIST] MBIST 86-bit 载荷的零/交替/稠密形态",
        ),
        CoverPointDef(
            "all_mode",
            {"all_off": Bin.values(0), "all_on": Bin.values(1)},
            description="[CK-MBIST-PIPE] bore_all 广播关闭/开启模式",
        ),
    ),
    description="[CK-MBIST, CK-MBIST-PIPE] MBIST 8 bank 旁路访问与管线广播覆盖组",
)

DTA_COVERAGE_DEFS = {
    "dta.reset": DTA_RESET_DEF,
    "dta.read": DTA_READ_DEF,
    "dta.write": DTA_WRITE_DEF,
    "dta.conflict": DTA_CONFLICT_DEF,
    "dta.mbist": DTA_MBIST_DEF,
}

DTA_RESET_GROUP = DTA_RESET_DEF.instantiate("dta.reset")
DTA_READ_GROUP = DTA_READ_DEF.instantiate("dta.read")
DTA_WRITE_GROUP = DTA_WRITE_DEF.instantiate("dta.write")
DTA_CONFLICT_GROUP = DTA_CONFLICT_DEF.instantiate("dta.conflict")
DTA_MBIST_GROUP = DTA_MBIST_DEF.instantiate("dta.mbist")

DTA_COVERAGE_GROUPS = {
    "dta.reset": DTA_RESET_GROUP,
    "dta.read": DTA_READ_GROUP,
    "dta.write": DTA_WRITE_GROUP,
    "dta.conflict": DTA_CONFLICT_GROUP,
    "dta.mbist": DTA_MBIST_GROUP,
}


def instantiate_coverage(capture=True):
    if capture:
        return dict(DTA_COVERAGE_GROUPS)
    return {name: definition.instantiate(name, capture=False) for name, definition in DTA_COVERAGE_DEFS.items()}


def sample_reset(phase, ready):
    DTA_RESET_GROUP.sample({"phase": phase, "ready": ready})


def sample_read(port, way, set_idx, read_mode):
    DTA_READ_GROUP.sample(
        {
            "port": port,
            "way": way,
            "set_region": set_region(set_idx),
            "read_mode": read_mode,
        }
    )


def sample_write(way_en, tag, set_idx, write_sequence=0):
    DTA_WRITE_GROUP.sample(
        {
            "way_mask_kind": way_mask_kind(way_en),
            "tag_kind": tag_kind(tag),
            "set_region": set_region(set_idx),
            "write_sequence": write_sequence,
        }
    )


def sample_conflict(op_kind, functional_const_zero=True):
    if functional_const_zero:
        DTA_CONFLICT_GROUP.sample({"op_kind": op_kind, "dft_mode": 0})
    else:
        DTA_CONFLICT_GROUP.sample({"op_kind": op_kind})


def sample_mbist(array_id, op, wmask, payload, all_mode):
    DTA_MBIST_GROUP.sample(
        {
            "array_id": array_id,
            "op": op,
            "wmask": wmask,
            "payload_kind": payload_kind(payload),
            "all_mode": all_mode,
        }
    )
