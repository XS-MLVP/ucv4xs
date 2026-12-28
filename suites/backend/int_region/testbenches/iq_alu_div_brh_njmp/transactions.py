"""Hardware transaction types and legal encoding helpers."""

from dataclasses import asdict, dataclass, replace

# FuType enum order in FuType.scala: jmp, link, brh, ..., alu, ..., div.
FU_NJMP = 1 << 0
FU_BRH = 1 << 2
FU_ALU = 1 << 6
FU_DIV = 1 << 8

SRC_IMM = 0
SRC_REG = 1
SRC_BUSY = 0
SRC_RDY = 1
SUPPORTED_FU_TYPES = frozenset((FU_NJMP, FU_BRH, FU_ALU, FU_DIV))


def _check_bits(name, value, width):
    if not isinstance(value, int) or isinstance(value, bool):
        if value not in (0, 1):
            raise TypeError(f"{name} must be an integer field value")
    if value < 0 or value >= (1 << width):
        raise ValueError(f"{name}={value} does not fit in {width} bits")


@dataclass(frozen=True)
class Uop:
    """One RegionInUop payload sent on an enqueue channel."""

    rob: int
    fu_type: int = FU_ALU
    fu_op_type: int = 0
    chan: int = 0
    is_rvc: int = 0
    pred_taken: int = 0
    ftq_flag: int = 0
    ftq_value: int = 0
    ftq_offset: int = 0
    src_type_0: int = SRC_IMM
    src_type_1: int = SRC_IMM
    src_state_0: int = SRC_RDY
    src_state_1: int = SRC_RDY
    psrc_0: int = 0
    psrc_1: int = 0
    rf_wen: int = 0
    pdest: int = 0
    sel_imm: int = 0
    imm: int = 0
    rob_flag: int = 0
    rob_is_former: int = 0
    ras_action: int = 0
    use_reg_cache_0: int = 0
    use_reg_cache_1: int = 0
    reg_cache_idx_0: int = 0
    reg_cache_idx_1: int = 0
    dep_0_0: int = 0
    dep_0_1: int = 0
    dep_0_2: int = 0
    dep_1_0: int = 0
    dep_1_1: int = 0
    dep_1_2: int = 0

    def __post_init__(self):
        if self.fu_type not in SUPPORTED_FU_TYPES:
            raise ValueError(
                f"fu_type={self.fu_type:#x} is outside the ALU/DIV/BRH/NJMP instance"
            )
        widths = {
            "rob": 8,
            "fu_op_type": 12,
            "chan": 3,
            "is_rvc": 1,
            "pred_taken": 1,
            "ftq_flag": 1,
            "ftq_value": 6,
            "ftq_offset": 5,
            "src_type_0": 4,
            "src_type_1": 4,
            "src_state_0": 1,
            "src_state_1": 1,
            "psrc_0": 8,
            "psrc_1": 8,
            "rf_wen": 1,
            "pdest": 8,
            "sel_imm": 4,
            "imm": 32,
            "rob_flag": 1,
            "rob_is_former": 1,
            "ras_action": 2,
            "use_reg_cache_0": 1,
            "use_reg_cache_1": 1,
            "reg_cache_idx_0": 6,
            "reg_cache_idx_1": 6,
            "dep_0_0": 2,
            "dep_0_1": 2,
            "dep_0_2": 2,
            "dep_1_0": 2,
            "dep_1_1": 2,
            "dep_1_2": 2,
        }
        for name, width in widths.items():
            _check_bits(name, getattr(self, name), width)
        if self.src_type_0 not in (SRC_IMM, SRC_REG) or self.src_type_1 not in (
            SRC_IMM,
            SRC_REG,
        ):
            raise ValueError("only integer immediate and xp sources are legal here")

    def drive_dict(self, valid=1):
        data = {
            "valid": int(valid),
            "isRVC": self.is_rvc,
            "predTaken": self.pred_taken,
            "ftqPtr_flag": self.ftq_flag,
            "ftqPtr_value": self.ftq_value,
            "ftqOffset": self.ftq_offset,
            "srcType_0": self.src_type_0,
            "srcType_1": self.src_type_1,
            "fuType": self.fu_type,
            "fuOpType": self.fu_op_type,
            "rfWen": self.rf_wen,
            "selImm": self.sel_imm,
            "imm": self.imm,
            "robIdx_flag": self.rob_flag,
            "robIdx_value": self.rob,
            "robIdx_isFormer": self.rob_is_former,
            "chanelIdx": self.chan,
            "psrc_0": self.psrc_0,
            "psrc_1": self.psrc_1,
            "pdest": self.pdest,
            "rasAction": self.ras_action,
            "srcState_0": self.src_state_0,
            "srcState_1": self.src_state_1,
            "useRegCache_0": self.use_reg_cache_0,
            "useRegCache_1": self.use_reg_cache_1,
            "regCacheIdx_0": self.reg_cache_idx_0,
            "regCacheIdx_1": self.reg_cache_idx_1,
            "srcLoadDependency_0_0": self.dep_0_0,
            "srcLoadDependency_0_1": self.dep_0_1,
            "srcLoadDependency_0_2": self.dep_0_2,
            "srcLoadDependency_1_0": self.dep_1_0,
            "srcLoadDependency_1_1": self.dep_1_1,
            "srcLoadDependency_1_2": self.dep_1_2,
        }
        member_names = set(self.__dataclass_fields__)
        assert member_names <= {
            "rob",
            "fu_type",
            "fu_op_type",
            "chan",
            "is_rvc",
            "pred_taken",
            "ftq_flag",
            "ftq_value",
            "ftq_offset",
            "src_type_0",
            "src_type_1",
            "src_state_0",
            "src_state_1",
            "psrc_0",
            "psrc_1",
            "rf_wen",
            "pdest",
            "sel_imm",
            "imm",
            "rob_flag",
            "rob_is_former",
            "ras_action",
            "use_reg_cache_0",
            "use_reg_cache_1",
            "reg_cache_idx_0",
            "reg_cache_idx_1",
            "dep_0_0",
            "dep_0_1",
            "dep_0_2",
            "dep_1_0",
            "dep_1_1",
            "dep_1_2",
        }
        return data


def make_uop(rob, fu_type=FU_ALU, **overrides):
    """Construct a legal ready-by-default uop with a unique ROB identity."""
    base = Uop(rob=rob, fu_type=fu_type)
    return replace(base, **overrides)


def make_alu(rob, **overrides):
    return make_uop(rob, FU_ALU, **overrides)


def make_div(rob, **overrides):
    return make_uop(rob, FU_DIV, **overrides)


def make_brh(rob, **overrides):
    return make_uop(rob, FU_BRH, **overrides)


def make_njmp(rob, **overrides):
    return make_uop(rob, FU_NJMP, **overrides)


def row_dict(item):
    """Return a plain immutable comparison record for checker evidence."""
    return asdict(item)
