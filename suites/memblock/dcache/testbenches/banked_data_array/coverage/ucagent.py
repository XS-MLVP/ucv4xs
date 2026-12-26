from toffee import Bin, CoverGroupDef, CoverPointDef, Iff


def _mask_shape8(mask, bank_base):
    window = (mask >> bank_base) & 0xFF
    if window == 0xFF:
        return 0
    if window == 0:
        return 3
    if window & (window - 1) == 0:
        return 2
    return 1


def _mask_shape32(mask):
    mask &= 0xFFFFFFFF
    if mask == 0xFFFFFFFF:
        return 0
    if mask == 0:
        return 3
    if mask & (mask - 1) == 0:
        return 2
    return 1


def _write_effect(wmask_bit, dup_valid_bit):
    if wmask_bit and dup_valid_bit:
        return 0
    if wmask_bit and not dup_valid_bit:
        return 1
    if not wmask_bit and dup_valid_bit:
        return 2
    return 3


def _data_pattern(value):
    value &= 0xFFFF
    if value == 0:
        return 0
    if value == 0xFFFF:
        return 1
    if value in (0xAAAA, 0x5555):
        return 2
    if value & (value - 1) == 0:
        return 3
    return 4


READ = CoverGroupDef(
    "bda.read",
    (
        CoverPointDef(
            "port",
            {"port0": Bin.values(0), "port1": Bin.values(1), "port2": Bin.values(2)},
            description="[CK-RD-MAP, CK-RD-WAY] 读端口编号，来自已接受读请求",
        ),
        CoverPointDef(
            "bank_mask_shape",
            {
                "full": Bin.values(0),
                "partial": Bin.values(1),
                "single": Bin.values(2),
                "zero": Bin.values(3),
            },
            description="[CK-RD-MAP] 8-bank 窗口内 bankMask 形态（全/部分/单/全 0）",
        ),
        CoverPointDef(
            "way",
            {
                "way0": Bin.values(0),
                "way1": Bin.values(1),
                "way2": Bin.values(2),
                "way3": Bin.values(3),
            },
            description="[CK-RD-WAY] 读请求 way_en 选中的 way",
        ),
        CoverPointDef(
            "bank_base_region",
            {
                "base0": Bin.values(0),
                "base8": Bin.values(8),
                "base16": Bin.values(16),
                "base24": Bin.values(24),
            },
            description="[CK-RD-MAP, CK-RD-ADDR] 读窗口 bankBase=bank&~7 的边界区间",
        ),
        CoverPointDef(
            "bank_slot",
            {f"slot{j}": Bin.values(j) for j in range(8)},
            description="[CK-RD-MAP] 窗口内 bank 槽位 j=0..7",
        ),
        CoverPointDef(
            "addr_source_region",
            {"low": Bin.values(0), "high": Bin.values(1)},
            description="[CK-RD-ADDR] 读窗口来自 bank 0..15(addr_dup) 或 16..31(addr)",
        ),
        CoverPointDef(
            "addr_dup_relation",
            {"same": Bin.values(0), "different": Bin.values(1)},
            description="[CK-RD-ADDR] 读请求 addr 与 addr_dup 的 set 关系",
        ),
    ),
    description="[CK-RD-MAP, CK-RD-ADDR, CK-RD-WAY] 读端口选择、bankMask、way 与地址窗口覆盖",
)

WRITE = CoverGroupDef(
    "bda.write",
    (
        CoverPointDef(
            "wmask_shape",
            {
                "all1": Bin.values(0),
                "single": Bin.values(1),
                "multi": Bin.values(2),
                "zero": Bin.values(3),
            },
            description="[CK-WR-MASK] io_write_bits_wmask 形态",
        ),
        CoverPointDef(
            "dup_effect",
            {
                "accepted": Bin.values(0),
                "reject_dup0": Bin.values(1),
                "reject_wmask0": Bin.values(2),
                "neither": Bin.values(3),
            },
            description="[CK-WR-DUP] wmask 与 write_dup valid 对单 bank 的生效组合",
        ),
        CoverPointDef(
            "way",
            {
                "way0": Bin.values(0),
                "way1": Bin.values(1),
                "way2": Bin.values(2),
                "way3": Bin.values(3),
            },
            description="[CK-WR-STORE, CK-WR-ADDR] 写 dup way_en 选中的 way",
        ),
        CoverPointDef(
            "bank_index",
            {f"bank{i}": Bin.values(i) for i in range(32)},
            description="[CK-WR-STORE] 写请求涉及的绝对 bank 槽位 0..31",
        ),
        CoverPointDef(
            "dup_addr_relation",
            {"same": Bin.values(0), "different": Bin.values(1)},
            description="[CK-WR-ADDR] 同写请求内不同 bank 的 dup set 关系",
        ),
        CoverPointDef(
            "visibility",
            {"old": Bin.values(0), "new": Bin.values(1), "same_cycle": Bin.values(2)},
            iff=Iff.equals("visibility_observed", 1),
            description="[CK-WR-VIS] 写请求后实际读回观察的旧值/新值及同拍写读样本",
        ),
    ),
    description="[CK-WR-STORE, CK-WR-MASK, CK-WR-DUP, CK-WR-ADDR, CK-WR-VIS] 写存储、掩码、dup 与可见性覆盖",
)

LINE = CoverGroupDef(
    "bda.line",
    (
        CoverPointDef(
            "way",
            {
                "way0": Bin.values(0),
                "way1": Bin.values(1),
                "way2": Bin.values(2),
                "way3": Bin.values(3),
            },
            description="[CK-LINE-RD, CK-LINE-CTRL] readline 2-bit way 选择",
        ),
        CoverPointDef(
            "rmask_shape",
            {
                "full": Bin.values(0),
                "partial": Bin.values(1),
                "single": Bin.values(2),
                "zero": Bin.values(3),
            },
            description="[CK-LINE-RD] 32-bank rmask 形态",
        ),
        CoverPointDef(
            "ctrl_mode",
            {"update": Bin.values(0), "hold": Bin.values(1), "resume": Bin.values(2)},
            description="[CK-LINE-CTRL] readline 更新/保持/恢复控制序列",
        ),
    ),
    description="[CK-LINE-RD, CK-LINE-CTRL] 整线读数据选择与 can_go/stall/can_resp 控制覆盖",
)

CONFLICT = CoverGroupDef(
    "bda.conflict",
    (
        CoverPointDef(
            "kind",
            {
                "rr_cond": Bin.values(0),
                "rr_age": Bin.values(1),
                "rl_rd": Bin.values(2),
                "rl_wr": Bin.values(3),
                "wr_rd": Bin.values(4),
            },
            description="[CK-RR-COND, CK-RR-AGE, CK-RL-RD, CK-RL-WR, CK-WR-RD] 冲突观察类别",
        ),
        CoverPointDef(
            "rr_condition",
            {
                "conflict": Bin.values(0),
                "no_intersect": Bin.values(1),
                "same_set": Bin.values(2),
                "same_lqidx": Bin.values(3),
            },
            iff=Iff.equals("kind", 0),
            description="[CK-RR-COND] 读-读冲突条件的正反边界",
        ),
        CoverPointDef(
            "rr_age_winner",
            {"port0": Bin.values(0), "port1": Bin.values(1)},
            iff=Iff.equals("kind", 1),
            description="[CK-RR-AGE] 按 lqIdx 年龄判定的胜者端口",
        ),
        CoverPointDef(
            "rr_age_role",
            {"winner": Bin.values(0), "loser": Bin.values(1)},
            iff=Iff.equals("kind", 1),
            description="[CK-RR-AGE] 冲突端口胜者/失败者标志与 ready 观察",
        ),
        CoverPointDef(
            "rl_rd_condition",
            {"conflict": Bin.values(0), "no_intersect": Bin.values(1), "same_set": Bin.values(2)},
            iff=Iff.equals("kind", 2),
            description="[CK-RL-RD] 读端口与 readline 冲突条件边界",
        ),
        CoverPointDef(
            "rl_wr_condition",
            {
                "ready0_conflict": Bin.values(0),
                "ready1_no_intersect": Bin.values(1),
                "ready1_no_write": Bin.values(2),
            },
            iff=Iff.equals("kind", 3),
            description="[CK-RL-WR] readline 与已寄存写的 ready 条件",
        ),
        CoverPointDef(
            "wr_rd_condition",
            {
                "ready0_conflict": Bin.values(0),
                "ready1_no_intersect": Bin.values(1),
                "ready1_no_write": Bin.values(2),
                "hold_after_reject": Bin.values(3),
                "recover_ready1": Bin.values(4),
            },
            iff=Iff.equals("kind", 4),
            description="[CK-WR-RD] 写后读 ready、拒绝保持与恢复条件",
        ),
        CoverPointDef(
            "read_port",
            {"port0": Bin.values(0), "port1": Bin.values(1), "port2": Bin.values(2)},
            iff=Iff("kind", (2, 4)),
            description="[CK-RL-RD, CK-WR-RD] 冲突涉及的读端口",
        ),
    ),
    description="[CK-RR-COND, CK-RR-AGE, CK-RL-RD, CK-RL-WR, CK-WR-RD] 冲突条件、年龄与 ready 覆盖",
)

ECC = CoverGroupDef(
    "bda.ecc",
    (
        CoverPointDef(
            "path",
            {"read_port": Bin.values(0), "readline": Bin.values(1)},
            description="[CK-ECC-ROUNDTRIP] 功能数据往返的观察路径",
        ),
        CoverPointDef(
            "data_pattern",
            {
                "zero": Bin.values(0),
                "ones": Bin.values(1),
                "alternating": Bin.values(2),
                "single_bit": Bin.values(3),
                "random": Bin.values(4),
            },
            description="[CK-ECC-ROUNDTRIP] 经编码写路径写入/读回的代表数据模式",
        ),
        CoverPointDef(
            "bank_region",
            {"low": Bin.values(0), "high": Bin.values(1)},
            description="[CK-ECC-ROUNDTRIP] ECC 往返覆盖的 bank 半区分布",
        ),
        CoverPointDef(
            "way",
            {
                "way0": Bin.values(0),
                "way1": Bin.values(1),
                "way2": Bin.values(2),
                "way3": Bin.values(3),
            },
            description="[CK-ECC-ROUNDTRIP] ECC 往返覆盖的 way 分布",
        ),
    ),
    description="[CK-ECC-ROUNDTRIP] 编码写路径与功能读回数据往返覆盖",
)

FUNCTIONAL_GROUPS = {
    "bda.read": READ,
    "bda.write": WRITE,
    "bda.line": LINE,
    "bda.conflict": CONFLICT,
    "bda.ecc": ECC,
}


def instantiate_groups(capture=True):
    return {
        name: definition.instantiate(name, capture=capture)
        for name, definition in FUNCTIONAL_GROUPS.items()
    }


def sample_read(
    group,
    *,
    port,
    bank_mask,
    bank_base,
    way,
    addr_source_region,
    addr_dup_differs,
    bank_slots=None,
):
    base = bank_base & ~7
    slots = range(8) if bank_slots is None else bank_slots
    for slot in slots:
        group.sample(
            {
                "port": port,
                "bank_mask_shape": _mask_shape8(bank_mask, base),
                "way": way,
                "bank_base_region": base,
                "bank_slot": slot,
                "addr_source_region": addr_source_region,
                "addr_dup_relation": 1 if addr_dup_differs else 0,
            }
        )


def sample_write(
    group,
    *,
    wmask,
    dup_valid_mask,
    bank,
    way,
    dup_addr_differs,
    visibility,
    visibility_observed=False,
):
    group.sample(
        {
            "wmask_shape": _mask_shape32(wmask),
            "dup_effect": _write_effect(
                (wmask >> bank) & 1, (dup_valid_mask >> bank) & 1
            ),
            "way": way,
            "bank_index": bank,
            "dup_addr_relation": 1 if dup_addr_differs else 0,
            "visibility": visibility,
            "visibility_observed": 1 if visibility_observed else 0,
        }
    )


def sample_line(group, *, way, rmask, ctrl_mode):
    group.sample(
        {
            "way": way,
            "rmask_shape": _mask_shape32(rmask),
            "ctrl_mode": ctrl_mode,
        }
    )


def sample_conflict(
    group,
    *,
    kind,
    rr_condition=0,
    rr_age_winner=0,
    rr_age_role=0,
    rl_rd_condition=0,
    rl_wr_condition=0,
    wr_rd_condition=0,
    read_port=0,
):
    group.sample(
        {
            "kind": kind,
            "rr_condition": rr_condition,
            "rr_age_winner": rr_age_winner,
            "rr_age_role": rr_age_role,
            "rl_rd_condition": rl_rd_condition,
            "rl_wr_condition": rl_wr_condition,
            "wr_rd_condition": wr_rd_condition,
            "read_port": read_port,
        }
    )


def sample_ecc_roundtrip(group, *, path, value, bank, way):
    group.sample(
        {
            "path": path,
            "data_pattern": _data_pattern(value),
            "bank_region": 0 if bank < 16 else 1,
            "way": way,
        }
    )
