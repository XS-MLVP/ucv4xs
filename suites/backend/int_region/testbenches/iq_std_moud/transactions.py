"""Transaction objects for IssueQueueStdMoud requests."""

from dataclasses import dataclass


FU_STU = 1 << 17
FU_MOU = 1 << 18
LEGAL_FU_TYPES = (FU_STU, FU_MOU)

SRC_TYPE_XP = 0b0001
SRC_TYPE_FP = 0b0010


def _check_width(name: str, value: int, width: int) -> None:
    if not 0 <= value < (1 << width):
        raise ValueError(f"{name}={value} is outside {width}-bit unsigned range")


@dataclass(frozen=True)
class IssueRequest:
    """One accepted-candidate instruction presented to an enqueue port."""

    uid: int
    rob_value: int
    port: int = 0
    is_rvc: int = 0
    src_type: int = SRC_TYPE_XP
    fu_type: int = FU_STU
    fu_op_type: int = 0
    rob_flag: int = 0
    rob_former: int = 0
    channel: int = 0
    psrc: int = 0
    src_state: int = 1
    load_dep_0: int = 0
    load_dep_1: int = 0
    load_dep_2: int = 0
    use_reg_cache: int = 0
    reg_cache_idx: int = 0
    sq_first: int = 0
    sq_second: int = 0
    sq_value: int = 0

    def __post_init__(self):
        if self.port not in (0, 1):
            raise ValueError("port must be 0 or 1")
        if self.fu_type not in LEGAL_FU_TYPES:
            raise ValueError("fu_type must select one legal store-data class")
        if self.src_type not in (0, SRC_TYPE_XP, SRC_TYPE_FP):
            raise ValueError("src_type must be imm, xp, or fp in this contract")
        widths = {
            "uid": (self.uid, 16),
            "rob_value": (self.rob_value, 8),
            "is_rvc": (self.is_rvc, 1),
            "src_type": (self.src_type, 4),
            "fu_type": (self.fu_type, 32),
            "fu_op_type": (self.fu_op_type, 12),
            "rob_flag": (self.rob_flag, 1),
            "rob_former": (self.rob_former, 1),
            "channel": (self.channel, 3),
            "psrc": (self.psrc, 8),
            "src_state": (self.src_state, 1),
            "load_dep_0": (self.load_dep_0, 2),
            "load_dep_1": (self.load_dep_1, 2),
            "load_dep_2": (self.load_dep_2, 2),
            "use_reg_cache": (self.use_reg_cache, 1),
            "reg_cache_idx": (self.reg_cache_idx, 6),
            "sq_first": (self.sq_first, 1),
            "sq_second": (self.sq_second, 1),
            "sq_value": (self.sq_value, 6),
        }
        for name, (value, width) in widths.items():
            _check_width(name, value, width)

    @property
    def identity(self):
        return self.rob_flag, self.rob_value, self.rob_former

    def to_payload(self, valid: bool = True):
        return {
            "valid": int(valid),
            "is_rvc": self.is_rvc,
            "src_type": self.src_type,
            "fu_type": self.fu_type,
            "fu_op_type": self.fu_op_type,
            "rob_flag": self.rob_flag,
            "rob_value": self.rob_value,
            "rob_former": self.rob_former,
            "channel": self.channel,
            "psrc": self.psrc,
            "src_state": self.src_state,
            "load_dep_0": self.load_dep_0,
            "load_dep_1": self.load_dep_1,
            "load_dep_2": self.load_dep_2,
            "use_reg_cache": self.use_reg_cache,
            "reg_cache_idx": self.reg_cache_idx,
            "sq_first": self.sq_first,
            "sq_second": self.sq_second,
            "sq_value": self.sq_value,
        }
