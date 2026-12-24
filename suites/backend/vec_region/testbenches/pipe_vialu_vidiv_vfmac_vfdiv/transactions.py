"""Transaction types and semantic records for IssuePipeVialuVidivVfmacVfdiv.

The DUT has no ready/backpressure handshake. The producer presents one uop on
``in_is0Next_*`` with ``in_is0Next_valid``; the DUT accepts it on a clock rising
edge unless the request is flushed or reset. This module therefore separates
four distinct concepts so a test never confuses them with raw pin writes:

* **request emission** - ``Uop`` (a legal issue-queue payload) plus the
  same-cycle status/read-data inputs presented by the environment.
* **acceptance** - whether the presented uop was actually latched by is0 on the
  driven rising edge. Acceptance is derived from the independent input history,
  not read back from an internal DUT register (the DUT exports no is0/is1/is2
  valid pin).
* **response** - the exported ``out_is0Resp_*`` / ``out_is1Resp_*`` fields
  sampled on the same edge (a combinational response, not a completion).
* **finish** - the environment's end-of-test report of checker errors and the
  per-identity offered/accepted/completed ledger; it never resets, injects
  responses or advances cycles to clear obligations.

Identity is the ROB index carried by the uop. Numeric writeback data and the
post-bypass source operands are out of this layer's oracle scope
(R-FU-NUMERIC / S-BYPASS-SELECT stay unproven).
"""

from __future__ import annotations

from dataclasses import dataclass, field as dataclass_field
from typing import Any, Dict, List, Mapping, Optional, Tuple

UOP_PREFIX = "in_is0Next_bits_"
FLUSH_PREFIX = "in_flush_bits_"

# Widths of every exported ``in_is0Next_bits_*`` payload port, taken from the
# generated top wrapper. They are used only to validate transaction values; they
# never resize a DUT port.
UOP_FIELD_WIDTHS: Dict[str, int] = {
    UOP_PREFIX + "fuType": 32,
    UOP_PREFIX + "opcode": 12,
    UOP_PREFIX + "robIdx_flag": 1,
    UOP_PREFIX + "robIdx_value": 8,
    UOP_PREFIX + "robIdx_isFormer": 1,
    UOP_PREFIX + "chanelIdx": 3,
    UOP_PREFIX + "uopIdx": 3,
    UOP_PREFIX + "gpRen_0": 1,
    UOP_PREFIX + "gpRen_1": 1,
    UOP_PREFIX + "gpRen_2": 1,
    UOP_PREFIX + "fpRen_0": 1,
    UOP_PREFIX + "fpRen_1": 1,
    UOP_PREFIX + "fpRen_2": 1,
    UOP_PREFIX + "vpRen_0": 1,
    UOP_PREFIX + "vpRen_1": 1,
    UOP_PREFIX + "vpRen_2": 1,
    UOP_PREFIX + "psrc_0": 8,
    UOP_PREFIX + "psrc_1": 8,
    UOP_PREFIX + "psrc_2": 8,
    UOP_PREFIX + "psrcV0_valid": 1,
    UOP_PREFIX + "psrcV0_bits": 5,
    UOP_PREFIX + "psrcVl_valid": 1,
    UOP_PREFIX + "psrcVl_bits": 5,
    UOP_PREFIX + "imm": 5,
    UOP_PREFIX + "immType": 4,
    UOP_PREFIX + "bypassDelay_0": 2,
    UOP_PREFIX + "bypassDelay_1": 2,
    UOP_PREFIX + "bypassDelay_2": 2,
    UOP_PREFIX + "bypassSource_0_idx": 4,
    UOP_PREFIX + "bypassSource_1_idx": 4,
    UOP_PREFIX + "bypassSource_2_idx": 4,
    UOP_PREFIX + "gpWen": 1,
    UOP_PREFIX + "fpWen": 1,
    UOP_PREFIX + "vpWen": 1,
    UOP_PREFIX + "pdest": 8,
    UOP_PREFIX + "v0Wen": 1,
    UOP_PREFIX + "vlWen": 1,
    UOP_PREFIX + "pdestV0": 5,
    UOP_PREFIX + "fflagsWen": 1,
    UOP_PREFIX + "vxsatWen": 1,
    UOP_PREFIX + "latency": 3,
    UOP_PREFIX + "vm": 1,
    UOP_PREFIX + "src12Rev": 1,
    UOP_PREFIX + "frm": 3,
    UOP_PREFIX + "vtype_illegal": 1,
    UOP_PREFIX + "vtype_vma": 1,
    UOP_PREFIX + "vtype_vta": 1,
    UOP_PREFIX + "vtype_vsew": 3,
    UOP_PREFIX + "vtype_vlmul": 3,
}

# Legal input domain of this layer (R-INPUT-DOMAIN, inferred): the DUT exposes
# read-data ports only for vp src_0..2, fp src_0 and vl. A uop that sets a gp
# source or fp src_1/src_2 ren is outside this layer's legal domain and must be
# marked explicitly as an out-of-domain probe, never used as a functional
# counterexample.
LEGAL_DOMAIN_VIOLATIONS: Tuple[str, ...] = (
    UOP_PREFIX + "gpRen_0",
    UOP_PREFIX + "gpRen_1",
    UOP_PREFIX + "gpRen_2",
    UOP_PREFIX + "fpRen_1",
    UOP_PREFIX + "fpRen_2",
)

FLUSH_FIELD_WIDTHS: Dict[str, int] = {
    FLUSH_PREFIX + "level": 1,
    FLUSH_PREFIX + "robIdx_flag": 1,
    FLUSH_PREFIX + "robIdx_value": 8,
    FLUSH_PREFIX + "robIdx_isFormer": 1,
}


class TransactionError(ValueError):
    """A transaction violated the constructor or legal-domain contract."""


class IllegalDomainError(TransactionError):
    """A uop requested a source that this layer cannot legally consume."""


def unwrap(value: Any) -> int:
    """Return the integer payload of a Toffee value or a plain integer."""
    inner = getattr(value, "value", value)
    return int(inner)


def _coerce(name: str, value: Any, width: int) -> int:
    try:
        number = int(value)
    except (TypeError, ValueError) as error:
        raise TransactionError(
            f"field {name!r} must be an integer, got {value!r}") from error
    if number < 0 or number >= (1 << width):
        raise TransactionError(
            f"field {name!r}={number} does not fit its {width}-bit width")
    return number


@dataclass(frozen=True)
class OutputSnapshot:
    """Immutable sampled values of the exported output ports at one edge."""

    values: Mapping[str, int]
    cycle: int = 0

    @classmethod
    def from_bundle_value(cls, bundle_value: Any, cycle: int = 0) -> "OutputSnapshot":
        return cls(
            values={name: unwrap(value) for name, value in bundle_value.items()},
            cycle=cycle,
        )

    def get(self, name: str) -> int:
        try:
            return self.values[name]
        except KeyError as error:
            raise KeyError(f"output port {name!r} is not in the sampled snapshot") from error

    def __getitem__(self, name: str) -> int:
        return self.get(name)

    def as_dict(self) -> Dict[str, int]:
        return dict(self.values)


@dataclass(frozen=True)
class Uop:
    """One legal issue-queue uop presented on ``in_is0Next_bits_*``.

    ``fields`` holds only ``in_is0Next_bits_*`` entries. Unknown keys, keys from
    another channel, non-integer values and values that exceed the real port
    width are rejected at construction so a test cannot silently drive a
    read-data or writeback pin as if it were part of the uop. Unspecified fields
    keep the documented idle value 0; a missing required *port* is rejected by
    ``env.bundle`` rather than defaulted.
    """

    fields: Mapping[str, int] = dataclass_field(default_factory=dict)

    def __post_init__(self) -> None:
        if not isinstance(self.fields, Mapping):
            raise TransactionError("uop fields must be a mapping")
        for name, value in self.fields.items():
            if not name.startswith(UOP_PREFIX):
                raise TransactionError(
                    f"uop field {name!r} is not an {UOP_PREFIX}* payload")
            if name not in UOP_FIELD_WIDTHS:
                raise TransactionError(
                    f"uop field {name!r} is not a known issue-queue payload field")
            _coerce(name, value, UOP_FIELD_WIDTHS[name])

    def payload(self) -> Dict[str, int]:
        values = {name: int(value) for name, value in self.fields.items()}
        values["in_is0Next_valid"] = 1
        return values

    @property
    def identity(self) -> Tuple[int, int, int]:
        return (
            int(self.fields.get(UOP_PREFIX + "robIdx_flag", 0)),
            int(self.fields.get(UOP_PREFIX + "robIdx_value", 0)),
            int(self.fields.get(UOP_PREFIX + "robIdx_isFormer", 0)),
        )

    def legal_domain_errors(self) -> List[str]:
        """Return every out-of-domain source selection in this uop."""
        errors: List[str] = []
        for name in LEGAL_DOMAIN_VIOLATIONS:
            if int(self.fields.get(name, 0)):
                short = name[len(UOP_PREFIX):]
                errors.append(
                    f"{short}=1 selects a source with no read-data port in this "
                    f"layer (legal domain requires it to be 0)")
        return errors

    def require_legal_domain(self) -> None:
        """Raise ``IllegalDomainError`` unless the uop is in the legal domain."""
        errors = self.legal_domain_errors()
        if errors:
            raise IllegalDomainError("; ".join(errors))


@dataclass(frozen=True)
class FlushRequest:
    """One flush request presented on ``in_flush_bits_*``."""

    fields: Mapping[str, int] = dataclass_field(default_factory=dict)

    def __post_init__(self) -> None:
        if not isinstance(self.fields, Mapping):
            raise TransactionError("flush fields must be a mapping")
        for name, value in self.fields.items():
            if not name.startswith(FLUSH_PREFIX):
                raise TransactionError(
                    f"flush field {name!r} is not an {FLUSH_PREFIX}* payload")
            if name in FLUSH_FIELD_WIDTHS:
                _coerce(name, value, FLUSH_FIELD_WIDTHS[name])
            else:
                _coerce(name, value, 64)

    def payload(self) -> Dict[str, int]:
        values = {name: int(value) for name, value in self.fields.items()}
        values["in_flush_valid"] = 1
        return values

    @property
    def identity(self) -> Tuple[int, int, int]:
        return (
            int(self.fields.get(FLUSH_PREFIX + "robIdx_flag", 0)),
            int(self.fields.get(FLUSH_PREFIX + "robIdx_value", 0)),
            int(self.fields.get(FLUSH_PREFIX + "robIdx_isFormer", 0)),
        )


@dataclass(frozen=True)
class ResponseRecord:
    """Observed is0/is1 response at one cycle."""

    cycle: int
    stage: str
    success: int
    fail: int


@dataclass(frozen=True)
class WritebackRecord:
    """Observed ROB writeback identity at one cycle."""

    cycle: int
    identity: Tuple[int, int, int]


@dataclass(frozen=True)
class TransactionResult:
    """One presented cycle: emission, acceptance, response and raw snapshot.

    ``accepted`` is true only when the presented uop's identity was latched by
    is0 on this exact rising edge, derived from the independent input history;
    it is ``None`` when ``observable`` is false (reset, flush or a stale shadow)
    because the exported interface cannot distinguish acceptance then.
    ``snapshot`` is the same-edge exported-output sample; ``response`` extracts
    the is0/is1 response fields from it. None of these fields imply completion;
    completion is tracked separately in the environment ledger and reported by
    ``finish``.
    """

    cycle: int
    identity: Tuple[int, int, int]
    accepted: Optional[bool]
    snapshot: OutputSnapshot
    emitted_uop: Optional[Uop] = None
    flush_emitted: bool = False
    observable: bool = True

    def response(self, stage: str) -> ResponseRecord:
        return response_from_snapshot(self.snapshot, stage, self.cycle)


def response_from_snapshot(snapshot: OutputSnapshot, stage: str,
                           cycle: Optional[int] = None) -> ResponseRecord:
    """Extract one exported response channel from an immutable snapshot."""
    resolved_cycle = snapshot.cycle if cycle is None else cycle
    if stage == "is0":
        return ResponseRecord(
            cycle=resolved_cycle,
            stage="is0",
            success=snapshot.get("out_is0Resp_success"),
            fail=snapshot.get("out_is0Resp_fail"),
        )
    if stage == "is1":
        return ResponseRecord(
            cycle=resolved_cycle,
            stage="is1",
            success=snapshot.get("out_is1Resp_success"),
            fail=snapshot.get("out_is1Resp_fail"),
        )
    raise TransactionError(
        f"response stage {stage!r} has no exported response channel; "
        f"expected 'is0' or 'is1'")


def make_uop(**fields: int) -> Uop:
    """Build a uop from ``in_is0Next_bits_*`` keyword overrides."""
    return Uop(fields={name: int(value) for name, value in fields.items()})


def make_minimal_uop(rob_idx_value: int = 1, *, rob_idx_flag: int = 0,
                     rob_idx_is_former: int = 0, **overrides: int) -> Uop:
    """Build the minimal legal uop for the later basic-API tests.

    The independent criterion for this transaction is the input history itself:
    its ROB identity is ``(rob_idx_flag, rob_idx_value, rob_idx_is_former)``; it
    must be accepted on the rising edge where ``in_is0Next_valid`` is high with
    flush/reset inactive; ``out_is0Resp_fail`` must stay 0; once forwarded, the
    is1 response success must equal the is2 accept condition and all read-request
    rens must be 0 because no source is requested. Acceptance is not completion:
    a later test must still observe the identity on ``out_robWbNext_valid`` (or
    deliberately stop at the documented response obligation).
    """
    fields: Dict[str, int] = {
        UOP_PREFIX + "robIdx_flag": int(rob_idx_flag),
        UOP_PREFIX + "robIdx_value": int(rob_idx_value),
        UOP_PREFIX + "robIdx_isFormer": int(rob_idx_is_former),
        UOP_PREFIX + "fuType": 0,
        UOP_PREFIX + "opcode": 0,
        UOP_PREFIX + "latency": 0,
    }
    for name, value in overrides.items():
        if not name.startswith(UOP_PREFIX):
            name = UOP_PREFIX + name
        fields[name] = int(value)
    return Uop(fields=fields)


def make_flush(**fields: int) -> FlushRequest:
    """Build a flush request from ``in_flush_bits_*`` keyword overrides."""
    return FlushRequest(fields={name: int(value) for name, value in fields.items()})
