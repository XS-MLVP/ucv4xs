"""Transaction types for the DecodeStage transaction environment.

Field names and widths follow the accepted design specification and the real
exported port map in ``env/bundle.py``.  Constructors reject out-of-range
encodings instead of silently truncating them.
"""

from __future__ import annotations

from dataclasses import dataclass, fields
from typing import Dict, Tuple

from .bundle import CSR_INPUTS, MOP_BITS


class TransactionError(ValueError):
    """A transaction field is outside its accepted legal domain."""


def _check_width(name: str, value: int, width: int) -> int:
    if not isinstance(value, int) or isinstance(value, bool):
        raise TransactionError(f"{name} must be an int, got {type(value).__name__}")
    if value < 0 or value >= (1 << width):
        raise TransactionError(f"{name}={value} does not fit unsigned {width} bits")
    return value


_MOP_WIDTHS = dict(MOP_BITS)


@dataclass(frozen=True)
class MopRequest:
    """One upstream mop beat; ``instr`` is the only architecturally mandatory field."""

    instr: int
    foldpc: int = 0
    exceptionVec_20: int = 0
    exceptionVec_19: int = 0
    exceptionVec_12: int = 0
    exceptionVec_2: int = 0
    exceptionVec_1: int = 0
    satpFlushFirstFetchFault: int = 0
    isFetchMalAddr: int = 0
    trigger: int = 0
    isRVC: int = 0
    predTaken: int = 0
    crossPageIPFFix: int = 0
    ftqPtr_flag: int = 0
    ftqPtr_value: int = 0
    ftqOffset: int = 0
    vtype_illegal: int = 0
    vtype_vma: int = 0
    vtype_vta: int = 0
    vtype_vsew: int = 0
    vtype_vlmul: int = 0
    specvtype_illegal: int = 0
    specvtype_vma: int = 0
    specvtype_vta: int = 0
    specvtype_vsew: int = 0
    specvtype_vlmul: int = 0

    def __post_init__(self) -> None:
        for field in fields(self):
            _check_width(field.name, getattr(self, field.name), _MOP_WIDTHS[field.name])

    def to_payload(self) -> Dict[str, int]:
        return {f"bits_{field.name}": getattr(self, field.name) for field in fields(self)}


_CSR_WIDTHS = dict(CSR_INPUTS)


@dataclass(frozen=True)
class CsrConfig:
    """Real-time CSR/vtype configuration inputs; all-zero is the legal idle value."""

    csr_illegalInst_sfenceVMA: int = 0
    csr_illegalInst_sfencePart: int = 0
    csr_illegalInst_hfenceGVMA: int = 0
    csr_illegalInst_hfenceVVMA: int = 0
    csr_illegalInst_hlsv: int = 0
    csr_illegalInst_fsIsOff: int = 0
    csr_illegalInst_vsIsOff: int = 0
    csr_illegalInst_wfi: int = 0
    csr_illegalInst_wrs_nto: int = 0
    csr_illegalInst_frm: int = 0
    csr_illegalInst_cboZ: int = 0
    csr_illegalInst_cboCF: int = 0
    csr_illegalInst_cboI: int = 0
    csr_virtualInst_sfenceVMA: int = 0
    csr_virtualInst_sfencePart: int = 0
    csr_virtualInst_hfence: int = 0
    csr_virtualInst_hlsv: int = 0
    csr_virtualInst_wfi: int = 0
    csr_virtualInst_wrs_nto: int = 0
    csr_virtualInst_cboZ: int = 0
    csr_virtualInst_cboCF: int = 0
    csr_virtualInst_cboI: int = 0
    csr_special_cboI2F: int = 0
    csr_custom_high_density_rob_compression_enable: int = 0
    vstart: int = 0

    def __post_init__(self) -> None:
        for field in fields(self):
            width = 7 if field.name == "vstart" else _CSR_WIDTHS[field.name[4:]]
            _check_width(field.name, getattr(self, field.name), width)

    def to_payload(self) -> Dict[str, int]:
        return {field.name: getattr(self, field.name) for field in fields(self)}


@dataclass(frozen=True)
class StallReasons:
    """Eight 7-bit stall reasons driven into the DUT."""

    reasons: Tuple[int, int, int, int, int, int, int, int]

    def __post_init__(self) -> None:
        if len(self.reasons) != 8:
            raise TransactionError("StallReasons requires exactly 8 reasons")
        for index, reason in enumerate(self.reasons):
            _check_width(f"reason_{index}", reason, 7)

    def to_payload(self) -> Dict[str, int]:
        return {f"reason_{index}": reason for index, reason in enumerate(self.reasons)}


@dataclass(frozen=True)
class ControlState:
    """Reset and redirect control inputs."""

    reset: int = 0
    redirect_valid: int = 0

    def __post_init__(self) -> None:
        _check_width("reset", self.reset, 1)
        _check_width("redirect_valid", self.redirect_valid, 1)

    def to_payload(self) -> Dict[str, int]:
        return {"reset": self.reset, "redirect_valid": self.redirect_valid}


# Representative legal scalar instruction used only by basic API smoke tests.
# It is producer-provided stimulus, not an independent ISA decode oracle, so no
# field-value correctness is claimed from its presence.
SCALAR_NOP_INSTR = 0x00000013

_MOP_FIELD_NAMES = frozenset(field.name for field in fields(MopRequest))
_CSR_FIELD_NAMES = frozenset(field.name for field in fields(CsrConfig))


def make_mop_request(**values) -> MopRequest:
    """Build a request, rejecting unknown keys and a missing mandatory ``instr``."""
    unknown = sorted(set(values) - _MOP_FIELD_NAMES)
    if unknown:
        raise TransactionError(f"unknown mop request fields: {unknown}")
    if "instr" not in values:
        raise TransactionError("mop request requires the mandatory 'instr' field")
    return MopRequest(**values)


def make_csr_config(**values) -> CsrConfig:
    """Build a CSR configuration, rejecting unknown keys."""
    unknown = sorted(set(values) - _CSR_FIELD_NAMES)
    if unknown:
        raise TransactionError(f"unknown CSR configuration fields: {unknown}")
    return CsrConfig(**values)


@dataclass(frozen=True)
class MopIdentity:
    """Independent identity of one mop, established from the stimulus side.

    A response slot is a physical position and is never used to reconstruct this
    identity.  The same fields are recorded when the request is emitted so a
    later response can be matched by source channel, instruction and ``uopIdx``.
    """

    channel: int
    instr: int
    ftqPtr_flag: int = 0
    ftqPtr_value: int = 0
    ftqOffset: int = 0
    uopIdx: int = 0

    def __post_init__(self) -> None:
        _check_width("channel", self.channel, 3)
        _check_width("instr", self.instr, 32)
        _check_width("ftqPtr_flag", self.ftqPtr_flag, 1)
        _check_width("ftqPtr_value", self.ftqPtr_value, 6)
        _check_width("ftqOffset", self.ftqOffset, 5)
        _check_width("uopIdx", self.uopIdx, 3)

    @classmethod
    def from_request(cls, channel: int, request: MopRequest, uopIdx: int = 0) -> "MopIdentity":
        return cls(
            channel=channel,
            instr=request.instr,
            ftqPtr_flag=request.ftqPtr_flag,
            ftqPtr_value=request.ftqPtr_value,
            ftqOffset=request.ftqOffset,
            uopIdx=uopIdx,
        )
