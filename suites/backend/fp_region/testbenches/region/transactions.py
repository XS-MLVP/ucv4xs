"""Transaction types and legal uop constructors for FltRegionModule."""

from __future__ import annotations

from dataclasses import dataclass, field

FU_FALU = 1 << 11
FU_FMUL = 1 << 12
FU_FCVT = 1 << 13
FU_FDIV = 1 << 14
FU_FCMP = 1 << 15
FU_VALID_MASK = FU_FALU | FU_FMUL | FU_FCVT | FU_FDIV | FU_FCMP

FMT_F16 = 1
FMT_F32 = 2
FMT_F64 = 3

FMT_BITS = {FMT_F16: 16, FMT_F32: 32, FMT_F64: 64}
CANONICAL_NAN = {
    FMT_F16: 0x7E00,
    FMT_F32: 0x7FC00000,
    FMT_F64: 0x7FF8000000000000,
}

# XiangShan FP opcode field helpers (decoded from FAluFlt/FMulFlt/FPCVT/
# FloatCompare for the legal-instruction constructor API).
OP_FADD = 0
OP_FSUB = 1
OP_FMIN = 2
OP_FMAX = 3
OP_FMUL = 4
OP_FSGNJ = 5
OP_FSGNJN = 6
OP_FSGNJX = 7
OP_FMA_ADD = 0
OP_FMA_SUB = 4

CMP_FEQ = 0
CMP_FLE = 2
CMP_FLEQ = 3
CMP_FCLASS = 4
CMP_FLT = 6
CMP_FLTQ = 7


def make_opcode(op_field: int, fmt: int, *, bit3: int = 0, bit5: int = 0) -> int:
    if not 0 <= op_field <= 0xF:
        raise ValueError("op_field must fit 4 bits")
    if fmt not in (FMT_F16, FMT_F32, FMT_F64):
        raise ValueError("unsupported float format")
    return ((op_field & 0xF) << 6) | ((fmt & 0x3) << 1) | ((bit3 & 1) << 3) | ((bit5 & 1) << 5)


def make_cmp_opcode(cmp_code: int, fmt: int) -> int:
    if cmp_code not in (CMP_FEQ, CMP_FLE, CMP_FLEQ, CMP_FCLASS, CMP_FLT, CMP_FLTQ):
        raise ValueError("unsupported compare code")
    if fmt not in (FMT_F16, FMT_F32, FMT_F64):
        raise ValueError("unsupported float format")
    bit3 = 0 if cmp_code == CMP_FCLASS else 1
    return ((cmp_code & 0xF) << 4) | ((fmt & 0x3) << 1) | (bit3 << 3)


def make_div_opcode(fmt: int, sqrt: bool = False) -> int:
    if fmt not in (FMT_F16, FMT_F32, FMT_F64):
        raise ValueError("unsupported float format")
    return ((fmt & 0x3) << 1) | ((1 if sqrt else 0) << 3)


def make_fcvt_fp2int_opcode(src_fmt: int, dst_width: int, *, unsigned: bool = False) -> int:
    width_code = {16: 1, 32: 2, 64: 3}
    if dst_width not in width_code:
        raise ValueError("dst_width must be 16, 32 or 64")
    if src_fmt not in (FMT_F16, FMT_F32, FMT_F64):
        raise ValueError("unsupported float format")
    return (width_code[dst_width] << 7) | (src_fmt << 5) | (1 << 1) | ((1 if unsigned else 0) << 3)


def make_fcvt_fp2fp_opcode(dst_fmt: int, src_fmt: int) -> int:
    if dst_fmt not in (FMT_F16, FMT_F32, FMT_F64) or src_fmt not in (FMT_F16, FMT_F32, FMT_F64):
        raise ValueError("unsupported float format")
    if dst_fmt == src_fmt:
        raise ValueError("fp2fp conversion requires different formats")
    return (dst_fmt << 7) | (src_fmt << 5)


def make_fmv_opcode(fmt: int) -> int:
    if fmt not in (FMT_F32, FMT_F64):
        raise ValueError("fmv only supports f32/f64 width moves here")
    return (fmt << 7) | (3 << 1)


@dataclass
class Uop:
    """One dispatch-level FP uop as presented on a dispatch slot."""

    fuType: int
    opcode: int
    psrc_0: int = 0
    psrc_1: int = 0
    psrc_2: int = 0
    pdest: int = 0
    rob_value: int = 0
    rob_flag: int = 0
    rob_is_former: int = 0
    srcType_0: int = 2
    srcType_1: int = 2
    srcType_2: int = 2
    srcState_0: int = 1
    srcState_1: int = 1
    srcState_2: int = 1
    fpWen: int = 1
    gpWen: int = 0
    fflagsWen: int = 1
    frm: int = 0
    latency: int = 1
    src12Rev: int = 0
    uopIdx: int = 0
    chanelIdx: int = 0
    lastUop: int = 1
    loadDependency: tuple = field(default_factory=lambda: (0,) * 9)

    def validate(self) -> "Uop":
        if not isinstance(self.fuType, int) or self.fuType <= 0 or (self.fuType & ~FU_VALID_MASK):
            raise ValueError(f"unsupported fuType 0x{self.fuType:x}")
        if not isinstance(self.opcode, int) or not 0 <= self.opcode <= 0xFFF:
            raise ValueError(f"opcode out of 12-bit range: {self.opcode}")
        for name in ("psrc_0", "psrc_1", "psrc_2", "pdest", "rob_value"):
            value = getattr(self, name)
            if not isinstance(value, int) or not 0 <= value <= 0xFF:
                raise ValueError(f"{name} must be in 0..255, got {value}")
        for name in ("rob_flag", "rob_is_former", "srcState_0", "srcState_1", "srcState_2",
                     "fpWen", "gpWen", "fflagsWen", "src12Rev", "lastUop"):
            value = getattr(self, name)
            if value not in (0, 1):
                raise ValueError(f"{name} must be 0 or 1, got {value}")
        for name in ("srcType_0", "srcType_1", "srcType_2"):
            value = getattr(self, name)
            if not isinstance(value, int) or not 0 <= value <= 0xF:
                raise ValueError(f"{name} must be in 0..15, got {value}")
        if not 0 <= self.frm <= 7:
            raise ValueError(f"frm must be in 0..7, got {self.frm}")
        if not 0 <= self.latency <= 7:
            raise ValueError(f"latency must be in 0..7, got {self.latency}")
        if not 0 <= self.uopIdx <= 7:
            raise ValueError(f"uopIdx must be in 0..7, got {self.uopIdx}")
        if not 0 <= self.chanelIdx <= 3:
            raise ValueError(f"chanelIdx must be in 0..3, got {self.chanelIdx}")
        if len(self.loadDependency) != 9 or any(not 0 <= v <= 3 for v in self.loadDependency):
            raise ValueError("loadDependency must have 9 entries of 2-bit values")
        if not (self.fpWen or self.gpWen):
            raise ValueError("at least one of fpWen/gpWen must be set")
        return self

    @property
    def result_kind(self) -> str:
        """Expected writeback channel kind for the primary destination."""
        return "gpWbNext" if self.gpWen else "fpWbNext"

    def to_payload(self) -> dict:
        self.validate()
        p = {
            "valid": 1,
            "bits_fuType": self.fuType,
            "bits_opcode": self.opcode,
            "bits_srcType_0": self.srcType_0,
            "bits_srcType_1": self.srcType_1,
            "bits_srcType_2": self.srcType_2,
            "bits_srcState_0": self.srcState_0,
            "bits_srcState_1": self.srcState_1,
            "bits_srcState_2": self.srcState_2,
            "bits_psrc_0": self.psrc_0,
            "bits_psrc_1": self.psrc_1,
            "bits_psrc_2": self.psrc_2,
            "bits_pdest": self.pdest,
            "bits_robIdx_flag": self.rob_flag,
            "bits_robIdx_value": self.rob_value,
            "bits_robIdx_isFormer": self.rob_is_former,
            "bits_uopIdx": self.uopIdx,
            "bits_chanelIdx": self.chanelIdx,
            "bits_lastUop": self.lastUop,
            "bits_gpWen": self.gpWen,
            "bits_fpWen": self.fpWen,
            "bits_fflagsWen": self.fflagsWen,
            "bits_frm": self.frm,
            "bits_latency": self.latency,
            "bits_src12Rev": self.src12Rev,
        }
        idx = 0
        for i in range(3):
            for j in range(3):
                p[f"bits_srcLoadDependency_{i}_{j}"] = self.loadDependency[idx]
                idx += 1
        return p


def alu_op(field: int, fmt: int, *, psrc_0: int, psrc_1: int, pdest: int, rob_value: int,
           fuType: int = FU_FALU, latency: int = 1, **kwargs) -> Uop:
    return Uop(fuType=fuType, opcode=make_opcode(field, fmt), psrc_0=psrc_0, psrc_1=psrc_1,
               pdest=pdest, rob_value=rob_value, latency=latency, **kwargs).validate()


def mul_op(fmt: int, *, psrc_0: int, psrc_1: int, pdest: int, rob_value: int, **kwargs) -> Uop:
    return Uop(fuType=FU_FMUL, opcode=make_opcode(OP_FMUL, fmt, bit5=0), psrc_0=psrc_0,
               psrc_1=psrc_1, pdest=pdest, rob_value=rob_value, latency=2, **kwargs).validate()


def fma_op(fmt: int, *, psrc_0: int, psrc_1: int, psrc_2: int, pdest: int, rob_value: int,
           subtract: bool = False, **kwargs) -> Uop:
    return Uop(fuType=FU_FALU | FU_FMUL,
               opcode=make_opcode(OP_FMA_SUB if subtract else OP_FMA_ADD, fmt, bit5=1),
               psrc_0=psrc_0, psrc_1=psrc_1, psrc_2=psrc_2, pdest=pdest, rob_value=rob_value,
               latency=3, srcType_2=2, srcState_2=1, **kwargs).validate()


def div_op(fmt: int, *, psrc_0: int, psrc_1: int, pdest: int, rob_value: int, sqrt: bool = False,
           **kwargs) -> Uop:
    return Uop(fuType=FU_FDIV, opcode=make_div_opcode(fmt, sqrt=sqrt), psrc_0=psrc_0, psrc_1=psrc_1,
               pdest=pdest, rob_value=rob_value, latency=1, **kwargs).validate()


def fp2int_op(src_fmt: int, dst_width: int, *, psrc_0: int, pdest: int, rob_value: int,
              unsigned: bool = False, **kwargs) -> Uop:
    return Uop(fuType=FU_FCVT, opcode=make_fcvt_fp2int_opcode(src_fmt, dst_width, unsigned=unsigned),
               psrc_0=psrc_0, pdest=pdest, rob_value=rob_value, latency=3, fpWen=0, gpWen=1,
               **kwargs).validate()


def fp2fp_op(dst_fmt: int, src_fmt: int, *, psrc_0: int, pdest: int, rob_value: int, **kwargs) -> Uop:
    return Uop(fuType=FU_FCVT, opcode=make_fcvt_fp2fp_opcode(dst_fmt, src_fmt), psrc_0=psrc_0,
               pdest=pdest, rob_value=rob_value, latency=3, fpWen=1, gpWen=0, **kwargs).validate()


def fmv_op(fmt: int, *, to_gp: bool, psrc_0: int, pdest: int, rob_value: int, **kwargs) -> Uop:
    return Uop(fuType=FU_FCVT, opcode=make_fmv_opcode(fmt), psrc_0=psrc_0, pdest=pdest,
               rob_value=rob_value, latency=3, fpWen=0 if to_gp else 1, gpWen=1 if to_gp else 0,
               **kwargs).validate()


def fcmp_op(cmp_code: int, fmt: int, *, psrc_0: int, psrc_1: int, pdest: int, rob_value: int,
            **kwargs) -> Uop:
    return Uop(fuType=FU_FCMP, opcode=make_cmp_opcode(cmp_code, fmt), psrc_0=psrc_0, psrc_1=psrc_1,
               pdest=pdest, rob_value=rob_value, latency=3, fpWen=0, gpWen=1, **kwargs).validate()


@dataclass
class Writeback:
    """Observed writeback event captured on a real clock edge."""

    cycle: int
    pipe: int
    kind: str
    pdest: int
    data: int
    fflags: int
    rob_value: int
    rob_flag: int
    rob_is_former: int
