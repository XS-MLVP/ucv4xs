"""Transaction model and producer encoding for Region VSet verification."""

from dataclasses import dataclass


VSET_FU_TYPE = 0x80000

# VSetOpcodes from Region/vset-investigation.md: [isIll, vtypeX, avl[1:0]].
VSETIVLI_OP = 0x03
VSETVL_X0_X0_OP = 0x06

VSET_PHYS_ID = 0x20
VL_PHYS_ID = 1
DEST_PHYS_ID = 0x21
SRC_TYPE_NONE = 0
SRC_TYPE_GP = 1


def encode_vtype(vsew: int, vlmul: int, vta: int = 0, vma: int = 0) -> int:
    """Encode an architectural vtype value with vtr clear."""
    if not 0 <= vsew <= 7:
        raise ValueError(f"vsew out of range: {vsew}")
    if not 0 <= vlmul <= 7:
        raise ValueError(f"vlmul out of range: {vlmul}")
    if vta not in (0, 1) or vma not in (0, 1):
        raise ValueError("vta and vma must be 0 or 1")
    return (vma << 7) | (vta << 6) | (vsew << 3) | vlmul


@dataclass(frozen=True)
class VSetRequest:
    """One VSet instruction offered through dispatch channel 3_0."""

    uid: int
    kind: str
    vsew: int
    vlmul: int = 0
    vta: int = 0
    vma: int = 0
    avl: int = 0
    rd_is_zero: bool = False

    def __post_init__(self):
        if not 0 <= self.uid <= 0xFF:
            raise ValueError("uid must fit the 8-bit ROB identity field")
        if self.kind not in ("vsetivli", "vsetvl_x0_x0"):
            raise ValueError(f"unsupported VSet transaction kind: {self.kind}")
        encode_vtype(self.vsew, self.vlmul, self.vta, self.vma)
        if not 0 <= self.avl <= 31:
            raise ValueError("AVL immediate must fit five bits")
        if self.kind == "vsetvl_x0_x0" and not self.rd_is_zero:
            raise ValueError("vsetvl_x0_x0 requires rd=x0")

    @property
    def rs1_is_zero(self) -> bool:
        return self.kind in ("vsetivli", "vsetvl_x0_x0")

    @property
    def vtype_value(self) -> int:
        return encode_vtype(self.vsew, self.vlmul, self.vta, self.vma)

    def dispatch_value(self) -> dict:
        """Return the complete producer payload with all payload fields owned."""
        is_vsetvl = self.kind == "vsetvl_x0_x0"
        op_type = VSETVL_X0_X0_OP if is_vsetvl else VSETIVLI_OP
        imm = self.vtype_value if is_vsetvl else self.vtype_value | (self.avl << 10)
        return {
            "valid": 1,
            "fu_type": VSET_FU_TYPE,
            "fu_op_type": op_type,
            "rf_wen": 0 if self.rd_is_zero else 1,
            "vl_wen": 1,
            "sel_imm": 0,
            "imm": imm,
            "vtype_illegal": 0,
            "vtype_vma": self.vma,
            "vtype_vta": self.vta,
            "vtype_vsew": self.vsew,
            "vtype_vlmul": self.vlmul,
            "rob_idx_flag": 0,
            "rob_idx_value": self.uid,
            "rob_idx_is_former": 0,
            "channel_idx": 0,
            "psrc_0": 0,
            "psrc_1": VSET_PHYS_ID if is_vsetvl else 0,
            "psrc_vl": VL_PHYS_ID if is_vsetvl else 0,
            "pdest": 0 if self.rd_is_zero else DEST_PHYS_ID,
            "pdest_vl": VL_PHYS_ID,
            "src_type_0": SRC_TYPE_NONE,
            "src_type_1": SRC_TYPE_GP if is_vsetvl else SRC_TYPE_NONE,
            "src_state_0": 1,
            "src_state_1": 1,
            "src_load_dependency_0_0": 0,
            "src_load_dependency_0_1": 0,
            "src_load_dependency_0_2": 0,
            "src_load_dependency_1_0": 0,
            "src_load_dependency_1_1": 0,
            "src_load_dependency_1_2": 0,
            "use_reg_cache_0": 0,
            "use_reg_cache_1": 0,
            "reg_cache_idx_0": 0,
            "reg_cache_idx_1": VSET_PHYS_ID & 0x3F,
            "src_state_vl": 1,
        }


def idle_dispatch() -> dict:
    """Return a complete idle payload so no control field is left active."""
    return VSetRequest(uid=0, kind="vsetivli", vsew=0, avl=0, rd_is_zero=True).dispatch_value() | {
        "valid": 0
    }


@dataclass(frozen=True)
class AcceptedVSet:
    request: VSetRequest
    cycle: int


@dataclass(frozen=True)
class VSetResponse:
    cycle: int
    vtype_valid: int
    vtype_illegal: int
    vtype_vma: int
    vtype_vta: int
    vtype_vsew: int
    vtype_vlmul: int
    exu_valid: int
    pdest: int
    pdest_vl: int
    to_int_rf_valid: int
    to_vl_rf_valid: int
    to_vl_rf_bits: int
