"""Immutable leaf-port transactions and observations for RXRSP."""

from dataclasses import dataclass
from types import MappingProxyType
from typing import Mapping


def _check_unsigned_fields(fields):
    for name, value, width in fields:
        if not isinstance(value, int) or not 0 <= value < (1 << width):
            raise ValueError(f"{name}: expected a {width}-bit unsigned integer, got {value!r}")


@dataclass(frozen=True, slots=True)
class RxrspRequest:
    """One complete binary input vector, including the valid level.

    Supply all nine fields, including for valid=0. The constructor enforces
    physical widths. CHI producer legality depends on the OPEN encoding and
    history contracts in the design spec.
    """

    valid: int
    src_id: int
    txn_id: int
    opcode: int
    resp_err: int
    resp: int
    db_id: int
    pcrd_type: int
    trace_tag: int

    def __post_init__(self):
        _check_unsigned_fields((
            ("valid", self.valid, 1),
            ("src_id", self.src_id, 11),
            ("txn_id", self.txn_id, 12),
            ("opcode", self.opcode, 5),
            ("resp_err", self.resp_err, 2),
            ("resp", self.resp, 3),
            ("db_id", self.db_id, 12),
            ("pcrd_type", self.pcrd_type, 4),
            ("trace_tag", self.trace_tag, 1),
        ))


@dataclass(frozen=True, slots=True)
class RxrspResponse:
    """Complete leaf response or preissued expectation, even for valid=0."""

    valid: int
    mshr_id: int
    chi_opcode: int
    src_id: int
    db_id: int
    resp: int
    pcrd_type: int
    resp_err: int
    trace_tag: int

    def __post_init__(self):
        _check_unsigned_fields((
            ("valid", self.valid, 1),
            ("mshr_id", self.mshr_id, 8),
            ("chi_opcode", self.chi_opcode, 7),
            ("src_id", self.src_id, 11),
            ("db_id", self.db_id, 12),
            ("resp", self.resp, 3),
            ("pcrd_type", self.pcrd_type, 4),
            ("resp_err", self.resp_err, 2),
            ("trace_tag", self.trace_tag, 1),
        ))


@dataclass(frozen=True, slots=True)
class Drive:
    """Software position and immutable stimulus issued before native evaluation."""

    position: int
    request: RxrspRequest


@dataclass(frozen=True, slots=True)
class RxrspSnapshot:
    """One delivered observation with physical readbacks from the native wrapper."""

    position: int
    inputs: Mapping[str, int]
    outputs: Mapping[str, int]
    response: RxrspResponse

    def __post_init__(self):
        object.__setattr__(self, "inputs", MappingProxyType(dict(self.inputs)))
        object.__setattr__(self, "outputs", MappingProxyType(dict(self.outputs)))
