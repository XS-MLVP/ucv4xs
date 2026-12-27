"""Transaction types and legal LDU uop construction for IssueQueueLdu."""

from dataclasses import dataclass
from typing import Any


LDU_FU_TYPE = 1 << 16
SRC_TYPE_XP = 1
SRC_BUSY = 0
SRC_READY = 1


@dataclass(frozen=True)
class Uop:
    """One accepted-or-offered IssueQueueLdu transaction.

    ``uid`` is carried in robIdx_value and is unique within a test window.
    Other fields are intentionally distinct so payload mixing is detectable.
    """

    uid: int
    fu_type: int = LDU_FU_TYPE
    fu_op_type: int = 0
    imm: int = 0
    pdest: int = 0
    src_type: int = SRC_TYPE_XP
    psrc: int = 0
    src_state: int = SRC_READY
    rf_wen: int = 1
    fp_wen: int = 0
    vec_wen: int = 0
    v0_wen: int = 0
    is_rvc: int = 0
    ftq_flag: int = 0
    ftq_value: int = 0
    ftq_offset: int = 0
    rob_flag: int = 0
    rob_is_former: int = 0
    channel: int = 0
    sel_imm: int = 0
    vtype_illegal: int = 0
    vtype_vma: int = 0
    vtype_vta: int = 0
    vtype_vsew: int = 0
    vtype_vlmul: int = 0
    psrc_vl: int = 0
    psrc_v0: int = 0
    store_set_hit: int = 0
    wait_sq_first: int = 0
    wait_sq_second: int = 0
    wait_sq_value: int = 0
    load_wait_bit: int = 0
    load_wait_strict: int = 0
    ssid: int = 0
    use_reg_cache: int = 0
    reg_cache_idx: int = 0
    src_state_v0: int = 0
    src_state_vl: int = 0
    lq_flag: int = 0
    lq_value: int = 0
    sq_first_flag: int = 0
    sq_second_flag: int = 0
    sq_value: int = 0
    load_dependency_0: int = 0
    load_dependency_1: int = 0
    load_dependency_2: int = 0

    def validate(self, *, require_ldu: bool = True) -> None:
        """Reject out-of-range or non-LDU transactions at the API boundary."""
        if not 0 <= self.uid <= 0xFF:
            raise ValueError(f"uid must fit robIdx_value[7:0]: {self.uid}")
        if not 0 <= self.fu_type <= 0xFFFFFFFF:
            raise ValueError(f"fu_type must fit 32 bits: {self.fu_type}")
        if require_ldu and not (self.fu_type & LDU_FU_TYPE):
            raise ValueError("legal LDU uop requires fuType[16]=1")
        for name in (
            "src_type",
            "psrc",
            "pdest",
            "src_state",
            "rf_wen",
            "fp_wen",
            "vec_wen",
            "v0_wen",
            "psrc_vl",
            "psrc_v0",
            "lq_value",
            "sq_value",
        ):
            value = getattr(self, name)
            if not isinstance(value, int) or value < 0:
                raise ValueError(f"{name} must be a non-negative integer")
        if self.src_type > 0xF:
            raise ValueError(f"src_type must fit 4 bits: {self.src_type}")
        if self.psrc > 0xFF or self.pdest > 0xFF:
            raise ValueError("psrc/pdest must fit 8 bits")
        if self.src_state not in (SRC_BUSY, SRC_READY):
            raise ValueError(f"src_state must be busy(0) or ready(1): {self.src_state}")

    def to_enq_fields(self, valid: int = 1) -> dict[str, Any]:
        """Return the flat Bundle fields for one enqueue port."""
        uid = self.uid & 0xFF
        return {
            "valid": valid,
            "isRVC": self.is_rvc,
            "ftqPtr_flag": self.ftq_flag,
            "ftqPtr_value": (self.ftq_value or uid) & 0x3F,
            "ftqOffset": (self.ftq_offset or (uid & 0x1F)) & 0x1F,
            "srcType_0": self.src_type,
            "fuType": self.fu_type,
            "fuOpType": (self.fu_op_type or ((uid * 7) & 0xFFF)) & 0xFFF,
            "rfWen": self.rf_wen,
            "fpWen": self.fp_wen,
            "vecWen": self.vec_wen,
            "v0Wen": self.v0_wen,
            "selImm": self.sel_imm,
            "imm": (self.imm or (0x1000 + uid)) & 0xFFFFFFFF,
            "vtype_illegal": self.vtype_illegal,
            "vtype_vma": self.vtype_vma,
            "vtype_vta": self.vtype_vta,
            "vtype_vsew": self.vtype_vsew,
            "vtype_vlmul": self.vtype_vlmul,
            "robIdx_flag": self.rob_flag,
            "robIdx_value": uid,
            "robIdx_isFormer": self.rob_is_former,
            "chanelIdx": self.channel & 0x7,
            "psrc_0": self.psrc,
            "psrcVl": self.psrc_vl,
            "pdest": self.pdest or uid,
            "storeSetHit": self.store_set_hit,
            "waitSqIdx_first_flag": self.wait_sq_first,
            "waitSqIdx_second_flag": self.wait_sq_second,
            "waitSqIdx_value": self.wait_sq_value,
            "loadWaitBit": self.load_wait_bit,
            "loadWaitStrict": self.load_wait_strict,
            "ssid": self.ssid,
            "srcState_0": self.src_state,
            "srcLoadDependency_0_0": self.load_dependency_0,
            "srcLoadDependency_0_1": self.load_dependency_1,
            "srcLoadDependency_0_2": self.load_dependency_2,
            "useRegCache_0": self.use_reg_cache,
            "regCacheIdx_0": self.reg_cache_idx,
            "srcStateV0": self.src_state_v0,
            "srcStateVl": self.src_state_vl,
            "lqIdx_flag": self.lq_flag,
            "lqIdx_value": self.lq_value,
            "sqIdx_first_flag": self.sq_first_flag,
            "sqIdx_second_flag": self.sq_second_flag,
            "sqIdx_value": self.sq_value,
        }


@dataclass(frozen=True)
class OutputSnapshot:
    """Immutable public output snapshot captured at a rising-edge sample."""

    values: dict[str, int]

    def get(self, name: str, default: int | None = None) -> int:
        if name in self.values:
            return self.values[name]
        if default is not None:
            return default
        raise KeyError(name)

    @property
    def deq_valid(self) -> int:
        return self.values["deq_valid"]

    @property
    def enq_ready(self) -> int:
        return self.values["enq_ready"]

    @property
    def wakeup_valid(self) -> int:
        return self.values["wakeup_valid"]

    @property
    def valid_count(self) -> int:
        return self.values["validCnt"]
