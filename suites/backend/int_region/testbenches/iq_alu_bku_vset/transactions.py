"""Transaction types for the IssueQueueAluBkuVset slice."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any


FU_ALU = 1 << 6
FU_BKU = 1 << 10
FU_VSET = 1 << 19

VSET_OPTYPE_X0X2_KEEP = 0x16  # uvset_vtypex_vll: vtype from rs2, VL kept
VSET_OPTYPE_ORDINARY = 0x10    # uvset_vtypex_vlx: AVL from rs1


@dataclass(frozen=True)
class IssueUop:
    """One legal enqueue uop with all fields exported by the slice."""

    fu_type: int
    rob_idx: int
    pdest: int
    fu_op_type: int = 0
    src_type_0: int = 1
    src_type_1: int = 0
    rf_wen: int = 0
    vl_wen: int = 0
    sel_imm: int = 0
    imm: int = 0
    vtype_illegal: int = 0
    vtype_vma: int = 0
    vtype_vta: int = 0
    vtype_vsew: int = 1
    vtype_vlmul: int = 0
    rob_idx_flag: int = 0
    rob_idx_is_former: int = 0
    channel: int = 0
    psrc_0: int = 1
    psrc_1: int = 0
    psrc_vl: int = 0
    pdest_vl: int = 0
    src_state_0: int = 1
    src_state_1: int = 1
    src_state_vl: int = 1
    dep0_0: int = 0
    dep0_1: int = 0
    dep0_2: int = 0
    dep1_0: int = 0
    dep1_1: int = 0
    dep1_2: int = 0
    use_reg_cache_0: int = 0
    use_reg_cache_1: int = 0
    reg_cache_idx_0: int = 0
    reg_cache_idx_1: int = 0

    def __post_init__(self) -> None:
        bounded = {
            "fu_type": 32,
            "fu_op_type": 12,
            "rob_idx": 8,
            "pdest": 8,
            "src_type_0": 4,
            "src_type_1": 4,
            "sel_imm": 4,
            "imm": 32,
            "vtype_vsew": 3,
            "vtype_vlmul": 3,
            "channel": 3,
            "psrc_0": 8,
            "psrc_1": 8,
            "psrc_vl": 5,
            "pdest_vl": 5,
            "dep0_0": 2,
            "dep0_1": 2,
            "dep0_2": 2,
            "dep1_0": 2,
            "dep1_1": 2,
            "dep1_2": 2,
            "reg_cache_idx_0": 6,
            "reg_cache_idx_1": 6,
        }
        for name, width in bounded.items():
            value = getattr(self, name)
            if not isinstance(value, int) or not 0 <= value < (1 << width):
                raise ValueError(f"{name} must fit {width} bits, got {value!r}")
        booleans = (
            "rf_wen",
            "vl_wen",
            "vtype_illegal",
            "vtype_vma",
            "vtype_vta",
            "rob_idx_flag",
            "rob_idx_is_former",
            "src_state_0",
            "src_state_1",
            "src_state_vl",
            "use_reg_cache_0",
            "use_reg_cache_1",
        )
        for name in booleans:
            if getattr(self, name) not in (0, 1):
                raise ValueError(f"{name} must be 0 or 1, got {getattr(self, name)!r}")
        if self.fu_type not in (FU_ALU, FU_BKU, FU_VSET):
            raise ValueError(
                f"fu_type must be one of ALU/BKU/VSET one-hot values, got {self.fu_type:#x}"
            )

    def port_values(self, slot: int) -> dict[str, int]:
        """Map the transaction to the selected real enqueue channel."""

        if slot not in (0, 1):
            raise ValueError(f"enqueue slot must be 0 or 1, got {slot}")
        values = asdict(self)
        prefix = f"io_enq_{slot}_bits_"
        mapping = {
            "src_type_0": "srcType_0",
            "src_type_1": "srcType_1",
            "fu_type": "fuType",
            "fu_op_type": "fuOpType",
            "rf_wen": "rfWen",
            "vl_wen": "vlWen",
            "sel_imm": "selImm",
            "imm": "imm",
            "vtype_illegal": "vtype_illegal",
            "vtype_vma": "vtype_vma",
            "vtype_vta": "vtype_vta",
            "vtype_vsew": "vtype_vsew",
            "vtype_vlmul": "vtype_vlmul",
            "rob_idx_flag": "robIdx_flag",
            "rob_idx": "robIdx_value",
            "rob_idx_is_former": "robIdx_isFormer",
            "channel": "chanelIdx",
            "psrc_0": "psrc_0",
            "psrc_1": "psrc_1",
            "psrc_vl": "psrcVl",
            "pdest": "pdest",
            "pdest_vl": "pdestVl",
            "src_state_0": "srcState_0",
            "src_state_1": "srcState_1",
            "src_state_vl": "srcStateVl",
            "dep0_0": "srcLoadDependency_0_0",
            "dep0_1": "srcLoadDependency_0_1",
            "dep0_2": "srcLoadDependency_0_2",
            "dep1_0": "srcLoadDependency_1_0",
            "dep1_1": "srcLoadDependency_1_1",
            "dep1_2": "srcLoadDependency_1_2",
            "use_reg_cache_0": "useRegCache_0",
            "use_reg_cache_1": "useRegCache_1",
            "reg_cache_idx_0": "regCacheIdx_0",
            "reg_cache_idx_1": "regCacheIdx_1",
        }
        return {prefix + port: values[field] for field, port in mapping.items()}


@dataclass(frozen=True)
class CycleObservation:
    """Immutable single-cycle observation captured at one rising edge."""

    cycle: int
    pre_edge_ready: int
    enq_ready: int
    deq_valid: int
    deq_fu_type: int
    deq_rob_idx_flag: int
    deq_rob_idx_value: int
    deq_rob_idx_is_former: int
    deq_channel: int
    deq_rf_wen: int
    deq_vl_wen: int
    deq_pdest: int
    deq_pdest_vl: int
    deq_rc_idx_0: int
    deq_rc_idx_1: int
    deq_data_source_0: int
    deq_data_source_1: int
    deq_exu_source_0: int
    deq_exu_source_1: int
    deq_dep0: int
    deq_dep1: int
    deq_dep2: int
    og1_fu_op_type: int
    og1_sel_imm: int
    og1_imm: int
    og1_vtype_illegal: int
    og1_vtype_vma: int
    og1_vtype_vta: int
    og1_vtype_vsew: int
    og1_vtype_vlmul: int
    og1_psrc_0: int
    og1_psrc_1: int
    og1_psrc_vl: int
    wakeup_valid: int
    wakeup_rf_wen: int
    wakeup_pdest: int
    wakeup_is0lat: int
    busy_write: int
    valid_count: int
    raw_outputs: Any = None

    @property
    def identity(self) -> tuple[int, int, int, int]:
        return (
            self.deq_rob_idx_flag,
            self.deq_rob_idx_value,
            self.deq_rob_idx_is_former,
            self.deq_pdest,
        )
