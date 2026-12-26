"""Transaction definitions and legal-range validation for IssuePipe tests.

The DUT has no ready/backpressure; an IssueUop describes one legal producer beat
on in_is0Next_* and `to_inputs()` produces the named Bundle mapping. Validation
rejects unknown fields (dataclass raises TypeError), out-of-range widths and
unsupported enum values before any pin write.
"""

from dataclasses import dataclass, fields
from typing import Optional


def _check_width(name, value, width):
    if not isinstance(value, int) or isinstance(value, bool):
        raise TypeError(f"{name} must be int, got {type(value).__name__}")
    if value < 0 or value > ((1 << width) - 1):
        raise ValueError(f"{name}={value:#x} out of range for width {width}")


@dataclass
class IssueUop:
    fuType: int = 0
    opcode: int = 0
    robIdx_flag: int = 0
    robIdx_value: int = 0
    robIdx_isFormer: int = 0
    chanelIdx: int = 0
    uopIdx: int = 0
    gpRen_0: int = 0
    gpRen_1: int = 0
    gpRen_2: int = 0
    fpRen_0: int = 0
    fpRen_1: int = 0
    fpRen_2: int = 0
    vpRen_0: int = 0
    vpRen_1: int = 0
    vpRen_2: int = 0
    psrc_0: int = 0
    psrc_1: int = 0
    psrc_2: int = 0
    psrcV0_valid: int = 0
    psrcV0_bits: int = 0
    psrcVl_valid: int = 0
    psrcVl_bits: int = 0
    imm: int = 0
    immType: int = 0
    bypassDelay_0: int = 0
    bypassDelay_1: int = 0
    bypassDelay_2: int = 0
    bypassSource_0_idx: int = 0
    bypassSource_1_idx: int = 0
    bypassSource_2_idx: int = 0
    gpWen: int = 0
    fpWen: int = 0
    vpWen: int = 0
    pdest: int = 0
    v0Wen: int = 0
    vlWen: int = 0
    pdestV0: int = 0
    fflagsWen: int = 0
    vxsatWen: int = 0
    latency: int = 0
    vm: int = 0
    src12Rev: int = 0
    frm: int = 0
    vtype_illegal: int = 0
    vtype_vma: int = 0
    vtype_vta: int = 0
    vtype_vsew: int = 0
    vtype_vlmul: int = 0

    _WIDTHS = {
        "fuType": 32, "opcode": 12, "robIdx_flag": 1, "robIdx_value": 8,
        "robIdx_isFormer": 1, "chanelIdx": 3, "uopIdx": 3,
        "gpRen_0": 1, "gpRen_1": 1, "gpRen_2": 1,
        "fpRen_0": 1, "fpRen_1": 1, "fpRen_2": 1,
        "vpRen_0": 1, "vpRen_1": 1, "vpRen_2": 1,
        "psrc_0": 8, "psrc_1": 8, "psrc_2": 8,
        "psrcV0_valid": 1, "psrcV0_bits": 5,
        "psrcVl_valid": 1, "psrcVl_bits": 5,
        "imm": 5, "immType": 4,
        "bypassDelay_0": 2, "bypassDelay_1": 2, "bypassDelay_2": 2,
        "bypassSource_0_idx": 4, "bypassSource_1_idx": 4, "bypassSource_2_idx": 4,
        "gpWen": 1, "fpWen": 1, "vpWen": 1, "pdest": 8,
        "v0Wen": 1, "vlWen": 1, "pdestV0": 5,
        "fflagsWen": 1, "vxsatWen": 1, "latency": 3, "vm": 1,
        "src12Rev": 1, "frm": 3, "vtype_illegal": 1, "vtype_vma": 1,
        "vtype_vta": 1, "vtype_vsew": 3, "vtype_vlmul": 3,
    }

    def validate(self):
        for f in fields(self):
            if f.name.startswith("_"):
                continue
            _check_width(f.name, getattr(self, f.name), self._WIDTHS[f.name])
        if self.immType not in range(16):
            raise ValueError("immType must be 0..15")
        if self.vtype_vsew > 3:
            raise ValueError("vtype_vsew only 0..3 are architected for this model")
        return self

    def to_inputs(self):
        self.validate()
        out = {"in_is0Next_valid": 1}
        for f in fields(self):
            if f.name.startswith("_"):
                continue
            out[f"in_is0Next_bits_{f.name}"] = getattr(self, f.name)
        return out

    @property
    def dispatched_units(self):
        """Return names of fuType dispatch bits that are set."""
        bits = [
            ("alu", 21), ("mac", 22), ("move", 27), ("cvt", 26), ("fmac", 24),
        ]
        return [name for name, bit in bits if (self.fuType >> bit) & 1]


__all__ = ["IssueUop"]
