"""Transaction records and independent expectations for IssueQueueStaMou."""

from dataclasses import asdict, dataclass
from typing import Any


FU_ALU = 1 << 6
FU_STU = 1 << 17
FU_MOU = 1 << 18
SUPPORTED_FU_MASK = FU_STU | FU_MOU


@dataclass(frozen=True)
class IssueEntry:
    """One legal accepted enqueue operation, identified by rob_idx_value."""

    uid: int
    fu_type: int = FU_MOU
    src_state: int = 1
    psrc: int = 1
    pdest: int = 1
    rf_wen: int = 1
    rob_idx_flag: int = 0
    rob_idx_value: int | None = None
    rob_idx_is_former: int = 0
    ftq_ptr_flag: int = 0
    ftq_ptr_value: int = 0
    ftq_offset: int = 0
    is_rvc: int = 0
    src_type: int = 1
    fu_op_type: int = 0
    sel_imm: int = 0
    imm: int = 0
    vtype_illegal: int = 0
    vtype_vma: int = 0
    vtype_vta: int = 0
    vtype_vsew: int = 0
    vtype_vlmul: int = 0
    channel_idx: int = 0
    psrc_vl: int = 0
    store_set_hit: int = 0
    ssid: int = 0
    src_load_dep_0: int = 0
    src_load_dep_1: int = 0
    src_load_dep_2: int = 0
    use_reg_cache: int = 0
    reg_cache_idx: int = 0
    src_state_v0: int = 1
    src_state_vl: int = 1
    sq_idx_first_flag: int = 0
    sq_idx_second_flag: int = 0
    sq_idx_value: int = 0

    def __post_init__(self):
        widths = {
            "uid": 32,
            "fu_type": 32,
            "src_state": 1,
            "psrc": 8,
            "pdest": 8,
            "rf_wen": 1,
            "rob_idx_flag": 1,
            "rob_idx_value": 8,
            "rob_idx_is_former": 1,
            "ftq_ptr_flag": 1,
            "ftq_ptr_value": 6,
            "ftq_offset": 5,
            "is_rvc": 1,
            "src_type": 4,
            "fu_op_type": 12,
            "sel_imm": 4,
            "imm": 32,
            "vtype_illegal": 1,
            "vtype_vma": 1,
            "vtype_vta": 1,
            "vtype_vsew": 3,
            "vtype_vlmul": 3,
            "channel_idx": 3,
            "psrc_vl": 5,
            "store_set_hit": 1,
            "ssid": 6,
            "src_load_dep_0": 2,
            "src_load_dep_1": 2,
            "src_load_dep_2": 2,
            "use_reg_cache": 1,
            "reg_cache_idx": 6,
            "src_state_v0": 1,
            "src_state_vl": 1,
            "sq_idx_first_flag": 1,
            "sq_idx_second_flag": 1,
            "sq_idx_value": 6,
        }
        if self.rob_idx_value is None:
            object.__setattr__(self, "rob_idx_value", self.uid & 0xFF)
        for name, width in widths.items():
            value = getattr(self, name)
            if not isinstance(value, int):
                raise TypeError(f"{name} must be an integer, got {type(value).__name__}")
            if value < 0 or value >= (1 << width):
                raise ValueError(f"{name}={value} does not fit unsigned {width} bits")

    @property
    def supported(self) -> bool:
        return bool(self.fu_type & SUPPORTED_FU_MASK)

    @property
    def ready(self) -> bool:
        return bool(self.src_state)

    def to_bundle(self, valid: bool = True) -> dict[str, Any]:
        """Return the exact flattening expected by per-port enqueue Bundle."""
        return {
            "valid": int(valid),
            "is_rvc": self.is_rvc,
            "ftq_ptr_flag": self.ftq_ptr_flag,
            "ftq_ptr_value": self.ftq_ptr_value,
            "ftq_offset": self.ftq_offset,
            "src_type": self.src_type,
            "fu_type": self.fu_type,
            "fu_op_type": self.fu_op_type,
            "rf_wen": self.rf_wen,
            "sel_imm": self.sel_imm,
            "imm": self.imm,
            "vtype_illegal": self.vtype_illegal,
            "vtype_vma": self.vtype_vma,
            "vtype_vta": self.vtype_vta,
            "vtype_vsew": self.vtype_vsew,
            "vtype_vlmul": self.vtype_vlmul,
            "rob_idx_flag": self.rob_idx_flag,
            "rob_idx_value": self.rob_idx_value,
            "rob_idx_is_former": self.rob_idx_is_former,
            "channel_idx": self.channel_idx,
            "psrc_0": self.psrc,
            "psrc_vl": self.psrc_vl,
            "pdest": self.pdest,
            "store_set_hit": self.store_set_hit,
            "ssid": self.ssid,
            "src_state_0": self.src_state,
            "src_load_dep_0": self.src_load_dep_0,
            "src_load_dep_1": self.src_load_dep_1,
            "src_load_dep_2": self.src_load_dep_2,
            "use_reg_cache": self.use_reg_cache,
            "reg_cache_idx": self.reg_cache_idx,
            "src_state_v0": self.src_state_v0,
            "src_state_vl": self.src_state_vl,
            "sq_idx_first_flag": self.sq_idx_first_flag,
            "sq_idx_second_flag": self.sq_idx_second_flag,
            "sq_idx_value": self.sq_idx_value,
        }

    def expected_dequeue(self) -> dict[str, int]:
        """Independent projection of accepted fields into exported dequeue bits."""
        if self.src_type & 1 and self.psrc == 0:
            data_source = 0
        elif self.src_type == 0:
            data_source = 4
        else:
            data_source = 8
        if self.use_reg_cache and data_source & 8:
            data_source = 6
        return {
            "deq_rc_idx_0": self.reg_cache_idx,
            "deq_fu_type": self.fu_type & SUPPORTED_FU_MASK,
            "deq_rob_idx_flag": self.rob_idx_flag,
            "deq_rob_idx_value": self.rob_idx_value,
            "deq_rob_idx_is_former": self.rob_idx_is_former,
            "deq_channel_idx": self.channel_idx,
            "deq_rf_wen": self.rf_wen,
            "deq_pdest": self.pdest,
            "deq_ftq_idx_flag": self.ftq_ptr_flag,
            "deq_ftq_idx_value": self.ftq_ptr_value,
            "deq_ftq_offset": self.ftq_offset,
            "deq_data_source": data_source,
            "deq_exu_source": 0,
            "deq_load_dep_0": (self.src_load_dep_0 & 1) << 1,
            "deq_load_dep_1": (self.src_load_dep_1 & 1) << 1,
            "deq_load_dep_2": (self.src_load_dep_2 & 1) << 1,
            "deq_is_rvc": self.is_rvc,
            "deq_fu_op_type": self.fu_op_type,
            "deq_sel_imm": self.sel_imm,
            "deq_imm": self.imm & 0xFFF,
            "deq_vtype_illegal": self.vtype_illegal,
            "deq_vtype_vma": self.vtype_vma,
            "deq_vtype_vta": self.vtype_vta,
            "deq_vtype_vsew": self.vtype_vsew,
            "deq_vtype_vlmul": self.vtype_vlmul,
            "deq_psrc_0": self.psrc,
            "deq_psrc_v0": 0,
            "deq_psrc_vl": self.psrc_vl,
            "deq_store_set_hit": self.store_set_hit,
            "deq_ssid": self.ssid,
        }


@dataclass(frozen=True)
class CycleView:
    cycle: int
    ready: int
    accepted: tuple[int, ...]
    deq_valid: int
    deq_rob_idx_value: int
    deq_fu_type: int
    valid_cnt: int
    lrq_valid: int
    lrq_sq_idx_value: int
    output: dict[str, int]
    control: dict[str, Any]


@dataclass(frozen=True)
class DequeueView:
    valid: int
    fields: dict[str, int]

    @property
    def uid(self) -> int:
        return self.fields["deq_rob_idx_value"]


class IssueQueueOracle:
    """Small independent model for accepted/emitted identity conservation."""

    def __init__(self):
        self.accepted: list[IssueEntry] = []
        self.issued: set[int] = set()
        self.duplicate_issues: list[int] = []

    def accept(self, entry: IssueEntry) -> None:
        self.accepted.append(entry)

    def observe(self, view: DequeueView) -> None:
        if not view.valid:
            return
        uid = view.uid
        if uid in self.issued:
            self.duplicate_issues.append(uid)
        self.issued.add(uid)

    def expected_payload(self, uid: int) -> dict[str, int]:
        matches = [entry for entry in self.accepted if entry.uid == uid]
        if len(matches) != 1:
            raise AssertionError(f"expected exactly one accepted uid {uid}, found {len(matches)}")
        return matches[0].expected_dequeue()

    def issues_for(self, uid: int) -> int:
        return int(uid in self.issued)

    def as_serializable(self) -> dict[str, Any]:
        return {
            "accepted": [asdict(entry) for entry in self.accepted],
            "issued": sorted(self.issued),
            "duplicate_issues": self.duplicate_issues,
        }


def decode_outputs(snapshot) -> dict[str, int]:
    """Convert a BundleValue snapshot into immutable integer observations."""
    return {
        name: snapshot[name].as_int()
        for name in (
            "enq_ready",
            "valid_cnt",
            "deq_valid",
            "deq_rc_idx_0",
            "deq_fu_type",
            "deq_rob_idx_flag",
            "deq_rob_idx_value",
            "deq_rob_idx_is_former",
            "deq_channel_idx",
            "deq_rf_bank_ren_0",
            "deq_rf_bank_ren_1",
            "deq_rf_bank_ren_2",
            "deq_rf_bank_ren_3",
            "deq_v0_ren",
            "deq_vl_ren",
            "deq_rf_wen",
            "deq_pdest",
            "deq_ftq_idx_flag",
            "deq_ftq_idx_value",
            "deq_ftq_offset",
            "deq_data_source",
            "deq_exu_source",
            "deq_load_dep_0",
            "deq_load_dep_1",
            "deq_load_dep_2",
            "deq_is_rvc",
            "deq_fu_op_type",
            "deq_sel_imm",
            "deq_imm",
            "deq_vtype_illegal",
            "deq_vtype_vma",
            "deq_vtype_vta",
            "deq_vtype_vsew",
            "deq_vtype_vlmul",
            "deq_psrc_0",
            "deq_psrc_v0",
            "deq_psrc_vl",
            "deq_store_set_hit",
            "deq_ssid",
            "lrq_valid",
            "lrq_sq_idx_first_flag",
            "lrq_sq_idx_second_flag",
            "lrq_sq_idx_value",
        )
    }
