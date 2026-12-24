"""Transaction values and legal-domain validation for the IssueQueueVialu_1 environment.

Each transaction declares the legal domain that the real producer must satisfy
*before* the request reaches the DUT.  Widths are checked against the frozen
port metadata, structural omissions (missing source lanes, a wakeup delay on a
bank that has no delay field) raise instead of silently inheriting the driver's
idle zero, and mutually exclusive slots are rejected.  Values themselves are
never clamped or defaulted here.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Mapping


class TransactionError(ValueError):
    """A transaction violates the declared legal domain."""


class MissingFieldError(TransactionError):
    """A mandatory transaction field or lane was not supplied."""


# Scalar register-source lane count used by srcType/psrc/srcState.  A shorter
# tuple used to leave the uncovered lanes at the driver idle value, which is a
# silent zero fill, not an explicit legal input.
SRC_LANES = 3

# Per-bank wakeup metadata: lane count, pdest width, and whether the bank
# actually exports a bypass delay field.
WAKEUP_SPECS = {
    "gpWbVec": {"lanes": 9, "pdest_width": 8, "has_delay": False},
    "fpWbVec": {"lanes": 7, "pdest_width": 8, "has_delay": True},
    "v0WbVec": {"lanes": 7, "pdest_width": 5, "has_delay": False},
    "vlWb0Vec": {"lanes": 1, "pdest_width": 5, "has_delay": False},
    "vpWbM3Vec": {"lanes": 7, "pdest_width": 7, "has_delay": True},
}


def _check_width(name: str, value: int, width: int) -> None:
    if value is None:
        raise MissingFieldError(f"{name} is required but was not provided")
    if not isinstance(value, int):
        raise TypeError(f"{name} must be int, got {type(value).__name__}")
    if value < 0 or value >= (1 << width):
        raise TransactionError(f"{name}={value} does not fit in {width} bits")


def _check_lanes(name: str, values, width: int, lanes: int = SRC_LANES) -> None:
    if values is None:
        raise MissingFieldError(f"{name} is required but was not provided")
    if not isinstance(values, tuple):
        raise TransactionError(f"{name} must be a tuple, got {type(values).__name__}")
    if len(values) != lanes:
        raise MissingFieldError(
            f"{name} must have exactly {lanes} lanes, got {len(values)}; "
            "uncovered lanes are not zero-filled"
        )
    for index, value in enumerate(values):
        _check_width(f"{name}[{index}]", value, width)


@dataclass(frozen=True)
class EnqUop:
    """One enqueue request payload as offered by the real producer."""

    fu_type: int = 0
    opcode: int = 0
    vm: int = 0
    src12_rev: int = 0
    vtype_illegal: int = 0
    vtype_vma: int = 0
    vtype_vta: int = 0
    vtype_vsew: int = 0
    vtype_vlmul: int = 0
    src_type: tuple[int, int, int] = (0, 0, 0)
    v0_ren: int = 0
    vl_ren: int = 0
    uop_idx: int = 0
    vp_wen: int = 0
    v0_wen: int = 0
    sel_imm: int = 0
    imm: int = 0
    vxsat_wen: int = 0
    latency: int = 0
    rob_idx_flag: int = 0
    rob_idx_value: int = 0
    rob_idx_is_former: int = 0
    chanel_idx: int = 0
    psrc: tuple[int, int, int] = (0, 0, 0)
    psrc_v0: int = 0
    psrc_vl: int = 0
    pdest: int = 0
    pdest_v0: int = 0
    src_state: tuple[int, int, int] = (0, 0, 0)
    src_state_v0: int = 0
    src_state_vl: int = 0

    def __post_init__(self):
        widths = {
            "fu_type": 32,
            "opcode": 12,
            "vm": 1,
            "src12_rev": 1,
            "vtype_illegal": 1,
            "vtype_vma": 1,
            "vtype_vta": 1,
            "vtype_vsew": 3,
            "vtype_vlmul": 3,
            "v0_ren": 1,
            "vl_ren": 1,
            "uop_idx": 3,
            "vp_wen": 1,
            "v0_wen": 1,
            "sel_imm": 4,
            "imm": 32,
            "vxsat_wen": 1,
            "latency": 3,
            "rob_idx_flag": 1,
            "rob_idx_value": 8,
            "rob_idx_is_former": 1,
            "chanel_idx": 3,
            "psrc_v0": 5,
            "psrc_vl": 5,
            "pdest": 8,
            "pdest_v0": 5,
            "src_state_v0": 1,
            "src_state_vl": 1,
        }
        for name, width in widths.items():
            _check_width(name, getattr(self, name), width)
        _check_lanes("src_type", self.src_type, 4)
        _check_lanes("psrc", self.psrc, 8)
        _check_lanes("src_state", self.src_state, 1)

    def enq_fields(self) -> dict[str, int]:
        values = {
            "valid": 1,
            "bits_fuType": self.fu_type,
            "bits_opcode": self.opcode,
            "bits_vm": self.vm,
            "bits_src12Rev": self.src12_rev,
            "bits_vtype_illegal": self.vtype_illegal,
            "bits_vtype_vma": self.vtype_vma,
            "bits_vtype_vta": self.vtype_vta,
            "bits_vtype_vsew": self.vtype_vsew,
            "bits_vtype_vlmul": self.vtype_vlmul,
            "bits_v0Ren": self.v0_ren,
            "bits_vlRen": self.vl_ren,
            "bits_uopIdx": self.uop_idx,
            "bits_vpWen": self.vp_wen,
            "bits_v0Wen": self.v0_wen,
            "bits_selImm": self.sel_imm,
            "bits_imm": self.imm,
            "bits_vxsatWen": self.vxsat_wen,
            "bits_latency": self.latency,
            "bits_robIdx_flag": self.rob_idx_flag,
            "bits_robIdx_value": self.rob_idx_value,
            "bits_robIdx_isFormer": self.rob_idx_is_former,
            "bits_chanelIdx": self.chanel_idx,
            "bits_psrcV0": self.psrc_v0,
            "bits_psrcVl": self.psrc_vl,
            "bits_pdest": self.pdest,
            "bits_pdestV0": self.pdest_v0,
            "bits_srcStateV0": self.src_state_v0,
            "bits_srcStateVl": self.src_state_vl,
        }
        for index, value in enumerate(self.src_type):
            values[f"bits_srcType_{index}"] = value
        for index, value in enumerate(self.psrc):
            values[f"bits_psrc_{index}"] = value
        for index, value in enumerate(self.src_state):
            values[f"bits_srcState_{index}"] = value
        return values

    def issue_expectation(self) -> dict[str, int]:
        """Independent expected issue payload derived only from the input history.

        The DUT output never contributes to this mapping.  Fields the DUT does
        not export (bypass delay/source, psrcV0/Vl valid, imm[31:5]) are absent
        on purpose and stay unproven.
        """
        values = {
            "valid": 1,
            "bits_fuType": self.fu_type,
            "bits_opcode": self.opcode,
            "bits_robIdx_flag": self.rob_idx_flag,
            "bits_robIdx_value": self.rob_idx_value,
            "bits_robIdx_isFormer": self.rob_idx_is_former,
            "bits_chanelIdx": self.chanel_idx,
            "bits_uopIdx": self.uop_idx,
            "bits_imm": self.imm & 0x1F,
            "bits_immType": self.sel_imm,
            "bits_psrcV0_bits": self.psrc_v0,
            "bits_psrcVl_bits": self.psrc_vl,
            "bits_vpWen": self.vp_wen,
            "bits_pdest": self.pdest,
            "bits_v0Wen": self.v0_wen,
            "bits_pdestV0": self.pdest_v0,
            "bits_vxsatWen": self.vxsat_wen,
            "bits_latency": self.latency,
            "bits_vm": self.vm,
            "bits_src12Rev": self.src12_rev,
            "bits_vtype_illegal": self.vtype_illegal,
            "bits_vtype_vma": self.vtype_vma,
            "bits_vtype_vta": self.vtype_vta,
            "bits_vtype_vsew": self.vtype_vsew,
            "bits_vtype_vlmul": self.vtype_vlmul,
        }
        for index, value in enumerate(self.src_type):
            values[f"bits_gpRen_{index}"] = value & 1
            values[f"bits_fpRen_{index}"] = (value >> 1) & 1
            values[f"bits_vpRen_{index}"] = (value >> 2) & 1
        for index, value in enumerate(self.psrc):
            values[f"bits_psrc_{index}"] = value
        return values


@dataclass(frozen=True)
class FlushRequest:
    level: int = 0
    rob_idx_flag: int = 0
    rob_idx_value: int = 0
    rob_idx_is_former: int = 0

    def __post_init__(self):
        for name, value, width in (
            ("level", self.level, 1),
            ("rob_idx_flag", self.rob_idx_flag, 1),
            ("rob_idx_value", self.rob_idx_value, 8),
            ("rob_idx_is_former", self.rob_idx_is_former, 1),
        ):
            _check_width(name, value, width)

    def flush_fields(self) -> dict[str, int]:
        return {
            "valid": 1,
            "bits_level": self.level,
            "bits_robIdx_flag": self.rob_idx_flag,
            "bits_robIdx_value": self.rob_idx_value,
            "bits_robIdx_isFormer": self.rob_idx_is_former,
        }


@dataclass(frozen=True)
class WritebackResponse:
    is0_fail: int = 0
    is0_success: int = 0
    is1_fail: int = 0
    is1_success: int = 0

    def __post_init__(self):
        for name, value in (
            ("is0_fail", self.is0_fail),
            ("is0_success", self.is0_success),
            ("is1_fail", self.is1_fail),
            ("is1_success", self.is1_success),
        ):
            _check_width(name, value, 1)
        if self.is0_fail and self.is0_success:
            raise TransactionError("is0 cannot be both fail and success")
        if self.is1_fail and self.is1_success:
            raise TransactionError("is1 cannot be both fail and success")

    def is_active(self) -> bool:
        return bool(self.is0_fail or self.is0_success or self.is1_fail or self.is1_success)

    def response_fields(self) -> dict[str, int]:
        return {
            "is0_0_fail": self.is0_fail,
            "is0_0_success": self.is0_success,
            "is1_0_fail": self.is1_fail,
            "is1_0_success": self.is1_success,
        }


@dataclass(frozen=True)
class Wakeup:
    """A writeback wakeup pulse for one lane of a source bank."""

    group: str
    index: int = 0
    wen: int = 1
    pdest: int = 0
    delay: int = 0

    def __post_init__(self):
        if self.group not in WAKEUP_SPECS:
            raise TransactionError(f"unknown wakeup group {self.group!r}")
        spec = WAKEUP_SPECS[self.group]
        _check_width("index", self.index, 8)
        if self.index >= spec["lanes"]:
            raise TransactionError(
                f"wakeup index {self.index} out of range for {self.group} "
                f"(0..{spec['lanes'] - 1})"
            )
        _check_width("wen", self.wen, 1)
        _check_width("pdest", self.pdest, spec["pdest_width"])
        if spec["has_delay"]:
            _check_width("delay", self.delay, 2)
        elif self.delay != 0:
            raise TransactionError(
                f"{self.group} has no exported delay field; delay=0 required"
            )


@dataclass(frozen=True)
class BusyRead:
    vp: int = 0
    v0: int = 0

    def __post_init__(self):
        _check_width("vp", self.vp, 12)
        _check_width("v0", self.v0, 12)


@dataclass(frozen=True)
class SignalSnapshot:
    """Immutable snapshot of one channel sampled at a single observation."""

    values: Mapping[str, int] = field(default_factory=dict)

    def __getitem__(self, name: str) -> int:
        return self.values[name]

    def __contains__(self, name: str) -> bool:
        return name in self.values

    def as_dict(self) -> dict[str, int]:
        return dict(self.values)

    def field(self, name: str, default=None):
        return self.values.get(name, default)


@dataclass(frozen=True)
class CycleSnapshot:
    """All output channels captured at the same observation point."""

    issue: SignalSnapshot
    busy_out: SignalSnapshot
    status: SignalSnapshot
