"""Transactions and immutable cycle snapshots for IssueQueueAluI2fBrhNjmp."""

from dataclasses import dataclass, fields
from typing import Any, Dict, Iterable, Mapping, Tuple


FU_NJMP = 1 << 0
FU_BRH = 1 << 2
FU_I2F = 1 << 3
FU_ALU = 1 << 6

FU_KIND_BY_VALUE = {
    FU_NJMP: "njmp",
    FU_BRH: "brh",
    FU_I2F: "i2f",
    FU_ALU: "alu",
}
LEGAL_FU_TYPES = tuple(FU_KIND_BY_VALUE)
DEQ0_FU_TYPES = (FU_ALU, FU_I2F)
DEQ1_FU_TYPES = (FU_BRH, FU_NJMP)

SRC_TYPE_IMM = 0b0000
SRC_TYPE_PC = 0b0000
SRC_TYPE_XP = 0b0001
SRC_TYPE_FP = 0b0010
SRC_TYPE_VP = 0b0100
SRC_TYPE_V0 = 0b1000

SRC_STATE_BUSY = 0
SRC_STATE_RDY = 1

ENQ_FIELD_SUFFIXES = (
    "isRVC",
    "predTaken",
    "ftqPtr_flag",
    "ftqPtr_value",
    "ftqOffset",
    "srcType_0",
    "srcType_1",
    "fuType",
    "fuOpType",
    "rfWen",
    "fpWen",
    "selImm",
    "imm",
    "frm",
    "fflagsWen",
    "robIdx_flag",
    "robIdx_value",
    "robIdx_isFormer",
    "chanelIdx",
    "psrc_0",
    "psrc_1",
    "pdest",
    "rasAction",
    "srcState_0",
    "srcState_1",
    "srcLoadDependency_0_0",
    "srcLoadDependency_0_1",
    "srcLoadDependency_0_2",
    "srcLoadDependency_1_0",
    "srcLoadDependency_1_1",
    "srcLoadDependency_1_2",
    "useRegCache_0",
    "useRegCache_1",
    "regCacheIdx_0",
    "regCacheIdx_1",
)


def fu_kind(fu_type: int) -> str:
    try:
        return FU_KIND_BY_VALUE[fu_type]
    except KeyError as exc:
        raise ValueError(f"illegal fu_type {fu_type:#x}; expected one-hot {LEGAL_FU_TYPES}") from exc


def legal_deq_port(fu_type: int) -> int:
    if fu_type in DEQ0_FU_TYPES:
        return 0
    if fu_type in DEQ1_FU_TYPES:
        return 1
    raise ValueError(f"fu_type {fu_type:#x} is outside this DUT's legal set")


def _check_range(name: str, value: int, low: int, high: int) -> None:
    if type(value) is not int or not low <= value <= high:
        raise ValueError(f"illegal {name}={value!r}; expected int in [{low}, {high}]")


@dataclass(frozen=True)
class IssueRequest:
    """One legal RegionInUop transaction offered on an enqueue port."""

    rob_idx: int
    fu_type: int = FU_ALU
    fu_op_type: int = 0
    channel_idx: int = 0
    rob_flag: int = 0
    rob_is_former: int = 0
    is_rvc: int = 0
    pred_taken: int = 0
    ftq_ptr_flag: int = 0
    ftq_ptr_value: int = 0
    ftq_offset: int = 0
    src_type_0: int = SRC_TYPE_IMM
    src_type_1: int = SRC_TYPE_IMM
    src_state_0: int = SRC_STATE_RDY
    src_state_1: int = SRC_STATE_RDY
    psrc_0: int = 0
    psrc_1: int = 0
    pdest: int = 0
    rf_wen: int = 0
    fp_wen: int = 0
    sel_imm: int = 0
    imm: int = 0
    frm: int = 0
    fflags_wen: int = 0
    ras_action: int = 0
    src_load_dependency_0: Tuple[int, int, int] = (0, 0, 0)
    src_load_dependency_1: Tuple[int, int, int] = (0, 0, 0)
    use_reg_cache_0: int = 0
    use_reg_cache_1: int = 0
    reg_cache_idx_0: int = 0
    reg_cache_idx_1: int = 0

    def __post_init__(self) -> None:
        _check_range("rob_idx", self.rob_idx, 0, 0xFF)
        if self.fu_type not in FU_KIND_BY_VALUE:
            raise ValueError(
                f"illegal fu_type {self.fu_type:#x}; expected one of {LEGAL_FU_TYPES}"
            )
        _check_range("fu_op_type", self.fu_op_type, 0, 0xFFF)
        _check_range("channel_idx", self.channel_idx, 0, 0x7)
        for name in (
            "rob_flag",
            "rob_is_former",
            "is_rvc",
            "pred_taken",
            "ftq_ptr_flag",
            "rf_wen",
            "fp_wen",
            "fflags_wen",
            "src_state_0",
            "src_state_1",
            "use_reg_cache_0",
            "use_reg_cache_1",
        ):
            _check_range(name, getattr(self, name), 0, 1)
        _check_range("ftq_ptr_value", self.ftq_ptr_value, 0, 0x3F)
        _check_range("ftq_offset", self.ftq_offset, 0, 0x1F)
        _check_range("src_type_0", self.src_type_0, 0, 0xF)
        _check_range("src_type_1", self.src_type_1, 0, 0xF)
        _check_range("psrc_0", self.psrc_0, 0, 0xFF)
        _check_range("psrc_1", self.psrc_1, 0, 0xFF)
        _check_range("pdest", self.pdest, 0, 0xFF)
        _check_range("sel_imm", self.sel_imm, 0, 0xF)
        _check_range("imm", self.imm, 0, 0xFFFFFFFF)
        _check_range("frm", self.frm, 0, 0x7)
        _check_range("ras_action", self.ras_action, 0, 0x3)
        _check_range("reg_cache_idx_0", self.reg_cache_idx_0, 0, 0x3F)
        _check_range("reg_cache_idx_1", self.reg_cache_idx_1, 0, 0x3F)
        for src, deps in ((0, self.src_load_dependency_0), (1, self.src_load_dependency_1)):
            if len(deps) != 3:
                raise ValueError(f"src_load_dependency_{src} must have length 3")
            for dep in deps:
                _check_range(f"src_load_dependency_{src}", dep, 0, 0x3)

    @property
    def kind(self) -> str:
        return fu_kind(self.fu_type)

    @property
    def deq_port(self) -> int:
        return legal_deq_port(self.fu_type)

    def to_enq_fields(self) -> Dict[str, int]:
        return {
            "valid": 1,
            "isRVC": self.is_rvc,
            "predTaken": self.pred_taken,
            "ftqPtr_flag": self.ftq_ptr_flag,
            "ftqPtr_value": self.ftq_ptr_value,
            "ftqOffset": self.ftq_offset,
            "srcType_0": self.src_type_0,
            "srcType_1": self.src_type_1,
            "fuType": self.fu_type,
            "fuOpType": self.fu_op_type,
            "rfWen": self.rf_wen,
            "fpWen": self.fp_wen,
            "selImm": self.sel_imm,
            "imm": self.imm,
            "frm": self.frm,
            "fflagsWen": self.fflags_wen,
            "robIdx_flag": self.rob_flag,
            "robIdx_value": self.rob_idx,
            "robIdx_isFormer": self.rob_is_former,
            "chanelIdx": self.channel_idx,
            "psrc_0": self.psrc_0,
            "psrc_1": self.psrc_1,
            "pdest": self.pdest,
            "rasAction": self.ras_action,
            "srcState_0": self.src_state_0,
            "srcState_1": self.src_state_1,
            "srcLoadDependency_0_0": self.src_load_dependency_0[0],
            "srcLoadDependency_0_1": self.src_load_dependency_0[1],
            "srcLoadDependency_0_2": self.src_load_dependency_0[2],
            "srcLoadDependency_1_0": self.src_load_dependency_1[0],
            "srcLoadDependency_1_1": self.src_load_dependency_1[1],
            "srcLoadDependency_1_2": self.src_load_dependency_1[2],
            "useRegCache_0": self.use_reg_cache_0,
            "useRegCache_1": self.use_reg_cache_1,
            "regCacheIdx_0": self.reg_cache_idx_0,
            "regCacheIdx_1": self.reg_cache_idx_1,
        }


@dataclass(frozen=True)
class CycleSnapshot:
    """All driven inputs and sampled outputs for one rising edge."""

    cycle: int
    pre_enq_ready: int
    inputs: Mapping[str, Mapping[str, int]]
    outputs: Mapping[str, int]

    def input(self, group: str, key: str) -> int:
        return int(self.inputs[group][key])

    def output(self, key: str) -> int:
        try:
            return int(self.outputs[key])
        except KeyError as exc:
            raise KeyError(f"no sampled output {key!r}") from exc

    def accepted(self, port: int) -> bool:
        if port not in (0, 1):
            raise ValueError(f"invalid enqueue port {port}")
        return bool(
            self.pre_enq_ready
            and self.inputs[f"enq{port}"]["valid"]
            and not self.inputs["control"]["flush_valid"]
        )

    @property
    def enq_ready(self) -> int:
        return self.output("enq_status.enq_0_ready")

    @property
    def deq0_valid(self) -> int:
        return self.output("deq0.valid")

    @property
    def deq1_valid(self) -> int:
        return self.output("deq1.valid")

    def deq_fields(self, port: int) -> Dict[str, int]:
        prefix = f"deq{port}."
        return {k[len(prefix):]: v for k, v in self.outputs.items() if k.startswith(prefix)}

    def deq_og1_fields(self, port: int) -> Dict[str, int]:
        prefix = f"deq_og1_{port}."
        return {k[len(prefix):]: v for k, v in self.outputs.items() if k.startswith(prefix)}

    def wakeup_fields(self) -> Dict[str, int]:
        prefix = "wakeup_to_iq."
        return {k[len(prefix):]: v for k, v in self.outputs.items() if k.startswith(prefix)}

    @property
    def valid_cnt_0(self) -> int:
        return self.output("valid_counters.validCntDeqVec_0")

    @property
    def valid_cnt_1(self) -> int:
        return self.output("valid_counters.validCntDeqVec_1")

    @property
    def busy_table_i2f(self) -> int:
        return self.output("busy_outputs.busyTableI2F")

    @property
    def fp_wb_busy_write(self) -> int:
        return self.output("busy_outputs.fpWbBusyTableWrite")

    def deq_observation(self, port: int) -> Dict[str, Any]:
        fields_map = self.deq_fields(port)
        if not fields_map.get("valid", 0):
            return {}
        return {
            "cycle": self.cycle,
            "port": port,
            "rob_idx": fields_map.get("robIdx_value", 0),
            "rob_flag": fields_map.get("robIdx_flag", 0),
            "rob_is_former": fields_map.get("robIdx_isFormer", 0),
            "channel_idx": fields_map.get("chanelIdx", 0),
            "fu_type": fields_map.get("fuType", 0),
            "fu_kind": FU_KIND_BY_VALUE.get(fields_map.get("fuType", 0), "invalid"),
            "fields": fields_map,
            "og1": self.deq_og1_fields(port),
        }


def merge_known(schema: Mapping[str, str], updates: Mapping[str, Any], group: str) -> Dict[str, int]:
    """Merge updates into a bundle group, rejecting unknown keys."""
    unknown = sorted(set(updates) - set(schema))
    if unknown:
        raise KeyError(f"unknown fields for bundle group {group!r}: {unknown}")
    for key, value in updates.items():
        if type(value) is not int:
            raise TypeError(f"{group}.{key} must be int, got {type(value).__name__}")
    return {key: int(value) for key, value in updates.items()}
