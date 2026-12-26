"""Transaction definitions for VecRegionModule dispatch and vstd requests."""

from __future__ import annotations

from dataclasses import dataclass, asdict

DISPATCH_FIELDS = (
    "valid", "bits_fuType", "bits_opcode", "bits_vm", "bits_src12Rev",
    "bits_vtype_illegal", "bits_vtype_vma", "bits_vtype_vta",
    "bits_vtype_vsew", "bits_vtype_vlmul", "bits_oldVType_illegal",
    "bits_oldVType_vma", "bits_oldVType_vta", "bits_oldVType_vsew",
    "bits_oldVType_vlmul", "bits_srcType_0", "bits_srcType_1",
    "bits_srcType_2", "bits_v0Ren", "bits_vlRen", "bits_uopIdx",
    "bits_lastUop", "bits_gpWen", "bits_fpWen", "bits_vpWen",
    "bits_v0Wen", "bits_vlWen", "bits_selImm", "bits_imm", "bits_frm",
    "bits_fflagsWen", "bits_vxsatWen", "bits_flushPipe", "bits_latency",
    "bits_robIdx_flag", "bits_robIdx_value", "bits_robIdx_isFormer",
    "bits_chanelIdx", "bits_psrc_0", "bits_psrc_1", "bits_psrc_2",
    "bits_psrcV0", "bits_psrcVl", "bits_pdest", "bits_pdestV0",
    "bits_pdestVl", "bits_srcState_0", "bits_srcState_1",
    "bits_srcState_2", "bits_srcStateV0", "bits_srcStateVl",
    "bits_sqIdx_first_flag", "bits_sqIdx_second_flag", "bits_sqIdx_value",
)

VSTD_FIELDS = (
    "valid", "bits_fuType", "bits_opcode", "bits_vm", "bits_src12Rev",
    "bits_vtype_illegal", "bits_vtype_vma", "bits_vtype_vta",
    "bits_vtype_vsew", "bits_vtype_vlmul", "bits_oldVType_illegal",
    "bits_oldVType_vma", "bits_oldVType_vta", "bits_oldVType_vsew",
    "bits_oldVType_vlmul", "bits_srcType_0", "bits_v0Ren", "bits_vlRen",
    "bits_uopIdx", "bits_lastUop", "bits_gpWen", "bits_fpWen",
    "bits_vpWen", "bits_v0Wen", "bits_vlWen", "bits_selImm", "bits_imm",
    "bits_fflagsWen", "bits_vxsatWen", "bits_flushPipe", "bits_latency",
    "bits_robIdx_flag", "bits_robIdx_value", "bits_robIdx_isFormer",
    "bits_chanelIdx", "bits_psrc_0", "bits_psrcV0", "bits_psrcVl",
    "bits_pdest", "bits_pdestV0", "bits_pdestVl", "bits_srcState_0",
    "bits_srcStateV0", "bits_srcStateVl", "bits_sqIdx_first_flag",
    "bits_sqIdx_second_flag", "bits_sqIdx_value",
)

# Functional-unit one-hot bits observed in the RTL/interface contract.
FU_VSTD = 1 << 17
FU_VALU = 1 << 21
FU_VIMAC = 1 << 22
FU_VIDIV = 1 << 23
FU_VFMAC = 1 << 24
FU_VFDIV = 1 << 25
FU_VFCVT = 1 << 26
FU_VMOVE = 1 << 27

KNOWN_FU_TYPES = {FU_VSTD, FU_VALU, FU_VIMAC, FU_VIDIV, FU_VFMAC, FU_VFDIV, FU_VFCVT, FU_VMOVE}


def _check_range(name, value, bits):
    if not isinstance(value, int) or not 0 <= value < (1 << bits):
        raise ValueError(f"{name} out of {bits}-bit range: {value!r}")


@dataclass
class DispatchUop:
    """One vector uop offered to a dispatch channel."""

    fuType: int
    opcode: int
    robIdx_value: int
    pdest: int = 0
    pdestV0: int = 0
    latency: int = 0
    imm: int = 0
    selImm: int = 9
    vsew: int = 0
    vlmul: int = 0
    vm: int = 1
    srcType_0: int = 0
    srcType_1: int = 0
    srcType_2: int = 0
    psrc_0: int = 0
    psrc_1: int = 0
    psrc_2: int = 0
    srcState_0: int = 1
    srcState_1: int = 1
    srcState_2: int = 1
    srcStateV0: int = 1
    srcStateVl: int = 1
    vpWen: int = 1
    v0Wen: int = 0
    vlWen: int = 0
    gpWen: int = 0
    fpWen: int = 0
    fflagsWen: int = 0
    vxsatWen: int = 0
    frm: int = 0
    robIdx_flag: int = 0
    robIdx_isFormer: int = 0
    uopIdx: int = 0
    lastUop: int = 1
    sqIdx_first_flag: int = 0
    sqIdx_second_flag: int = 0
    sqIdx_value: int = 0

    def __post_init__(self):
        if self.fuType not in KNOWN_FU_TYPES:
            raise ValueError(f"unsupported fuType one-hot: {self.fuType:#x}")
        _check_range("opcode", self.opcode, 12)
        _check_range("robIdx_value", self.robIdx_value, 8)
        _check_range("pdest", self.pdest, 8)
        _check_range("pdestV0", self.pdestV0, 5)
        _check_range("latency", self.latency, 3)
        _check_range("imm", self.imm, 5)
        _check_range("selImm", self.selImm, 4)
        _check_range("vsew", self.vsew, 3)
        _check_range("vlmul", self.vlmul, 3)
        _check_range("frm", self.frm, 3)
        _check_range("sqIdx_value", self.sqIdx_value, 6)
        for name in ("srcType_0", "srcType_1", "srcType_2"):
            _check_range(name, getattr(self, name), 4)
        for name in ("vm", "srcState_0", "srcState_1", "srcState_2", "srcStateV0", "srcStateVl",
                     "vpWen", "v0Wen", "vlWen", "gpWen", "fpWen", "fflagsWen", "vxsatWen",
                     "robIdx_flag", "robIdx_isFormer", "lastUop"):
            if getattr(self, name) not in (0, 1):
                raise ValueError(f"{name} must be 0 or 1: {getattr(self, name)!r}")

    @classmethod
    def from_mapping(cls, mapping):
        allowed = set(cls.__dataclass_fields__)
        unknown = set(mapping) - allowed
        if unknown:
            raise ValueError(f"unknown DispatchUop fields: {sorted(unknown)}")
        missing = {"fuType", "opcode", "robIdx_value"} - set(mapping)
        if missing:
            raise ValueError(f"missing required DispatchUop fields: {sorted(missing)}")
        return cls(**mapping)

    def fields(self):
        values = {
            "valid": 1,
            "bits_fuType": self.fuType,
            "bits_opcode": self.opcode,
            "bits_vm": self.vm,
            "bits_src12Rev": 0,
            "bits_vtype_illegal": 0,
            "bits_vtype_vma": 0,
            "bits_vtype_vta": 0,
            "bits_vtype_vsew": self.vsew,
            "bits_vtype_vlmul": self.vlmul,
            "bits_oldVType_illegal": 0,
            "bits_oldVType_vma": 0,
            "bits_oldVType_vta": 0,
            "bits_oldVType_vsew": self.vsew,
            "bits_oldVType_vlmul": self.vlmul,
            "bits_srcType_0": self.srcType_0,
            "bits_srcType_1": self.srcType_1,
            "bits_srcType_2": self.srcType_2,
            "bits_v0Ren": 0,
            "bits_vlRen": 0,
            "bits_uopIdx": self.uopIdx,
            "bits_lastUop": self.lastUop,
            "bits_gpWen": self.gpWen,
            "bits_fpWen": self.fpWen,
            "bits_vpWen": self.vpWen,
            "bits_v0Wen": self.v0Wen,
            "bits_vlWen": self.vlWen,
            "bits_selImm": self.selImm,
            "bits_imm": self.imm,
            "bits_frm": self.frm,
            "bits_fflagsWen": self.fflagsWen,
            "bits_vxsatWen": self.vxsatWen,
            "bits_flushPipe": 0,
            "bits_latency": self.latency,
            "bits_robIdx_flag": self.robIdx_flag,
            "bits_robIdx_value": self.robIdx_value,
            "bits_robIdx_isFormer": self.robIdx_isFormer,
            "bits_chanelIdx": 0,
            "bits_psrc_0": self.psrc_0,
            "bits_psrc_1": self.psrc_1,
            "bits_psrc_2": self.psrc_2,
            "bits_psrcV0": 0,
            "bits_psrcVl": 0,
            "bits_pdest": self.pdest,
            "bits_pdestV0": self.pdestV0,
            "bits_pdestVl": 0,
            "bits_srcState_0": self.srcState_0,
            "bits_srcState_1": self.srcState_1,
            "bits_srcState_2": self.srcState_2,
            "bits_srcStateV0": self.srcStateV0,
            "bits_srcStateVl": self.srcStateVl,
            "bits_sqIdx_first_flag": self.sqIdx_first_flag,
            "bits_sqIdx_second_flag": self.sqIdx_second_flag,
            "bits_sqIdx_value": self.sqIdx_value,
        }
        return values

    def to_bundle(self, channel, slot):
        values = self.fields()
        if channel >= 2:
            values.pop("bits_frm", None)
        return {f"uop_{channel}_{slot}_{name}": value for name, value in values.items()}


@dataclass
class VstdUop:
    """One vector-store uop offered to a vstd queue."""

    opcode: int
    sqIdx_value: int
    robIdx_value: int
    fuType: int = FU_VSTD
    latency: int = 0
    vsew: int = 2
    vlmul: int = 0
    vm: int = 1
    srcType_0: int = 4
    psrc_0: int = 0
    pdest: int = 0
    srcState_0: int = 1
    srcStateV0: int = 1
    srcStateVl: int = 1
    sqIdx_first_flag: int = 1
    sqIdx_second_flag: int = 0
    lastUop: int = 1

    def __post_init__(self):
        _check_range("opcode", self.opcode, 12)
        _check_range("sqIdx_value", self.sqIdx_value, 6)
        _check_range("robIdx_value", self.robIdx_value, 8)
        _check_range("latency", self.latency, 3)
        _check_range("vsew", self.vsew, 3)
        _check_range("vlmul", self.vlmul, 3)
        _check_range("srcType_0", self.srcType_0, 4)
        _check_range("psrc_0", self.psrc_0, 8)
        _check_range("pdest", self.pdest, 8)

    @classmethod
    def from_mapping(cls, mapping):
        allowed = set(cls.__dataclass_fields__)
        unknown = set(mapping) - allowed
        if unknown:
            raise ValueError(f"unknown VstdUop fields: {sorted(unknown)}")
        missing = {"opcode", "sqIdx_value", "robIdx_value"} - set(mapping)
        if missing:
            raise ValueError(f"missing required VstdUop fields: {sorted(missing)}")
        return cls(**mapping)

    def fields(self):
        return {
            "valid": 1,
            "bits_fuType": self.fuType,
            "bits_opcode": self.opcode,
            "bits_vm": self.vm,
            "bits_src12Rev": 0,
            "bits_vtype_illegal": 0,
            "bits_vtype_vma": 0,
            "bits_vtype_vta": 0,
            "bits_vtype_vsew": self.vsew,
            "bits_vtype_vlmul": self.vlmul,
            "bits_oldVType_illegal": 0,
            "bits_oldVType_vma": 0,
            "bits_oldVType_vta": 0,
            "bits_oldVType_vsew": self.vsew,
            "bits_oldVType_vlmul": self.vlmul,
            "bits_srcType_0": self.srcType_0,
            "bits_v0Ren": 0,
            "bits_vlRen": 0,
            "bits_uopIdx": 0,
            "bits_lastUop": self.lastUop,
            "bits_gpWen": 0,
            "bits_fpWen": 0,
            "bits_vpWen": 0,
            "bits_v0Wen": 0,
            "bits_vlWen": 0,
            "bits_selImm": 0,
            "bits_imm": 0,
            "bits_fflagsWen": 0,
            "bits_vxsatWen": 0,
            "bits_flushPipe": 0,
            "bits_latency": self.latency,
            "bits_robIdx_flag": 0,
            "bits_robIdx_value": self.robIdx_value,
            "bits_robIdx_isFormer": 0,
            "bits_chanelIdx": 0,
            "bits_psrc_0": self.psrc_0,
            "bits_psrcV0": 0,
            "bits_psrcVl": 0,
            "bits_pdest": self.pdest,
            "bits_pdestV0": 0,
            "bits_pdestVl": 0,
            "bits_srcState_0": self.srcState_0,
            "bits_srcStateV0": self.srcStateV0,
            "bits_srcStateVl": self.srcStateVl,
            "bits_sqIdx_first_flag": self.sqIdx_first_flag,
            "bits_sqIdx_second_flag": self.sqIdx_second_flag,
            "bits_sqIdx_value": self.sqIdx_value,
        }

    def to_bundle(self, queue, slot):
        return {f"vstd_{queue}_{slot}_{name}": value for name, value in self.fields().items()}
