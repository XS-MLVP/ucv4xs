"""Transaction records for the IssuePipeVstd environment.

The field names mirror the logical channel names in ``env/bundle.py`` (and the
accepted port table in ``docs/spec/design/IssuePipeVstd.md``).  ``uid`` is a
software-side identity used by the independent model/checker; it is *not* a DUT
port and is never driven.

Legal-domain policy (producer contract, legal-stimulus method):

* every payload field is width-checked against the real exported port; an
  out-of-range or non-integer value raises immediately instead of being
  truncated or zero-filled;
* an offered ``IssueRequest`` must carry ``valid == 1``; empty cycles are
  represented by ``env.idle()`` rather than a request with ``valid == 0``;
* unknown keys are rejected by ``create``/``minimal`` and, naturally, by the
  dataclass constructor; missing keys are rejected instead of defaulted;
* ``uid`` is software identity with no physical pin.  The provided producer
  contract defines independent read/write enables and independent payload bits,
  so no mutual-exclusion relation is fabricated here; the only hard encoding
  relation enforced is the offered-valid rule.  Out-of-domain inputs that have
  no RTL reader (``is0WtFail``, ``gp/fp.wb0``, ``v0Wen``/``vlWen``) are
  documented in the design spec OPEN-UNUSED-01 and are never functional evidence.
"""

from dataclasses import asdict, dataclass
from typing import Any, Dict, Mapping, Tuple

__all__ = [
    "TransactionFieldError",
    "UnknownFieldError",
    "MissingFieldError",
    "IssueRequest",
    "IssueStatus",
    "FlushRequest",
    "Ex0Uop",
    "Acceptance",
    "ISSUE_REQUEST_FIELDS",
    "ISSUE_REQUEST_WIDTHS",
    "ISSUE_STATUS_FIELDS",
    "ISSUE_STATUS_WIDTHS",
    "FLUSH_FIELDS",
    "FLUSH_WIDTHS",
    "EX0_FIELDS",
    "MINIMAL_LEGAL_REQUEST",
    "VP_WB_LANES",
    "SQ_WB_FU_TYPE_CONST",
]

VP_WB_LANES = 7
GP_WB_LANES = 9
FP_WB_LANES = 7

# Documented constant observed on sq.wb.fuType (OPEN-CONST-01, observation only).
SQ_WB_FU_TYPE_CONST = 0x00020000


class TransactionFieldError(ValueError):
    """Raised when a transaction field is outside the producer-contract domain."""


class UnknownFieldError(TransactionFieldError):
    """Raised when a transaction receives a logical field the contract lacks."""


class MissingFieldError(TransactionFieldError):
    """Raised when a required producer-contract field is not supplied."""


def _as_int(owner: str, name: str, value: Any) -> int:
    if isinstance(value, bool):
        return int(value)
    if not isinstance(value, int):
        raise TransactionFieldError(
            f"{owner}.{name} must be an integer, got {type(value).__name__}"
        )
    return value


def _check_width(owner: str, name: str, value: Any, width: int) -> int:
    number = _as_int(owner, name, value)
    if number < 0 or number >= (1 << width):
        raise TransactionFieldError(
            f"{owner}.{name}={number!r} is outside {width}-bit range "
            f"[0, {(1 << width) - 1}]"
        )
    return number


def _check_uid(value: Any) -> int:
    if isinstance(value, bool):
        raise TransactionFieldError("IssueRequest.uid must be an integer identity")
    if not isinstance(value, int):
        raise TransactionFieldError(
            f"IssueRequest.uid must be an integer, got {type(value).__name__}"
        )
    if value < 0:
        raise TransactionFieldError(
            f"IssueRequest.uid={value} must be a non-negative software identity"
        )
    return value


def _reject_unknown(owner: str, supplied: Mapping[str, Any], allowed: Tuple[str, ...]) -> None:
    unknown = sorted(set(supplied) - set(allowed))
    if unknown:
        raise UnknownFieldError(
            f"{owner} got unknown field(s) {unknown}; allowed fields are "
            f"{list(allowed)}"
        )


def _require_present(owner: str, supplied: Mapping[str, Any], required: Tuple[str, ...]) -> None:
    missing = sorted(set(required) - set(supplied))
    if missing:
        raise MissingFieldError(
            f"{owner} is missing required field(s) {missing}; supply every "
            "producer-contract field explicitly (no zero-fill)"
        )


ISSUE_REQUEST_WIDTHS: Dict[str, int] = {
    "fuType": 32,
    "opcode": 12,
    "robIdx_flag": 1,
    "robIdx_value": 8,
    "robIdx_isFormer": 1,
    "chanelIdx": 3,
    "uopIdx": 3,
    "gpRen": 1,
    "fpRen": 1,
    "vpRen": 1,
    "psrc": 8,
    "bypassDelay": 2,
    "bypassSource_idx": 4,
    "gpWen": 1,
    "fpWen": 1,
    "vpWen": 1,
    "pdest": 8,
    "v0Wen": 1,
    "vlWen": 1,
    "latency": 3,
    "sqIdx_first_flag": 1,
    "sqIdx_second_flag": 1,
    "sqIdx_value": 6,
    "src12Rev": 1,
    "valid": 1,
}

ISSUE_REQUEST_FIELDS: Tuple[str, ...] = tuple(ISSUE_REQUEST_WIDTHS)

# Minimal legal transaction from the verification spec: one vector uop that is
# accepted, forwards through the normal pipeline, and satisfies the documented
# completion predicate (latency 0, vector write-enable select bit set).
MINIMAL_LEGAL_REQUEST: Dict[str, int] = {
    "fuType": 0x00020000,
    "opcode": 0x120,
    "robIdx_flag": 1,
    "robIdx_value": 0x10,
    "robIdx_isFormer": 1,
    "chanelIdx": 0,
    "uopIdx": 0,
    "gpRen": 0,
    "fpRen": 0,
    "vpRen": 1,
    "psrc": 0x2A,
    "bypassDelay": 0,
    "bypassSource_idx": 0,
    "gpWen": 0,
    "fpWen": 0,
    "vpWen": 1,
    "pdest": 0x15,
    "v0Wen": 0,
    "vlWen": 0,
    "latency": 0,
    "sqIdx_first_flag": 1,
    "sqIdx_second_flag": 0,
    "sqIdx_value": 0x05,
    "src12Rev": 0,
    "valid": 1,
}

_REQUEST_IDENTITY = ("uid",) + ISSUE_REQUEST_FIELDS
_REQUEST_REQUIRED = tuple(name for name in _REQUEST_IDENTITY if name != "valid")


@dataclass
class IssueRequest:
    """One offered, valid issue.request transaction (issue.request channel).

    ``valid`` is last and defaults to 1; an offered transaction is always valid,
    so empty cycles must use ``env.idle()``.  Use ``create``/``minimal`` for a
    mapping-based constructor that reports unknown and missing fields explicitly.
    """

    fuType: int
    opcode: int
    robIdx_flag: int
    robIdx_value: int
    robIdx_isFormer: int
    chanelIdx: int
    uopIdx: int
    gpRen: int
    fpRen: int
    vpRen: int
    psrc: int
    bypassDelay: int
    bypassSource_idx: int
    gpWen: int
    fpWen: int
    vpWen: int
    pdest: int
    v0Wen: int
    vlWen: int
    latency: int
    sqIdx_first_flag: int
    sqIdx_second_flag: int
    sqIdx_value: int
    src12Rev: int
    uid: int
    valid: int = 1

    def __post_init__(self) -> None:
        _check_uid(self.uid)
        for name, width in ISSUE_REQUEST_WIDTHS.items():
            _check_width("IssueRequest", name, getattr(self, name), width)
        if _as_int("IssueRequest", "valid", self.valid) != 1:
            raise TransactionFieldError(
                "IssueRequest represents one offered transaction and must have "
                "valid=1; use env.idle() for empty cycles"
            )

    @classmethod
    def create(cls, **values: Any) -> "IssueRequest":
        _reject_unknown("IssueRequest", values, _REQUEST_IDENTITY)
        _require_present("IssueRequest", values, _REQUEST_REQUIRED)
        if "valid" not in values:
            values["valid"] = 1
        return cls(**values)

    @classmethod
    def minimal(cls, uid: int, **overrides: Any) -> "IssueRequest":
        """Build the documented minimal legal transaction, with explicit overrides."""
        _reject_unknown("IssueRequest.minimal", overrides, ISSUE_REQUEST_FIELDS)
        values = dict(MINIMAL_LEGAL_REQUEST)
        values["uid"] = uid
        values.update(overrides)
        return cls.create(**values)

    def inputs(self) -> Dict[str, int]:
        return {name: int(getattr(self, name)) for name in ISSUE_REQUEST_FIELDS}

    def independent_expected(self, raw_data: int = 0) -> "Ex0Uop":
        """Fixed forwarding identity from request history (P-EX0-OUTPUT).

        The expected value is a pure function of the offered request and the
        independently held raw operand; it never reads a DUT output.
        """
        return Ex0Uop.forwarded_from(self, raw_data)


ISSUE_STATUS_WIDTHS: Dict[str, int] = {
    "is0RdFail": 1,
    "is0WtFail": 1,
    "is0LdCancel": 1,
}

ISSUE_STATUS_FIELDS: Tuple[str, ...] = ("is0RdFail", "is0WtFail", "is0LdCancel")
_STATUS_REQUIRED = ("is0RdFail", "is0LdCancel")


@dataclass
class IssueStatus:
    """Entry-failure inputs (issue.status channel).

    ``is0WtFail`` has no RTL reader (OPEN-UNUSED-01); it defaults to 0 and is
    documented out-of-domain rather than used as a functional criterion.
    """

    is0RdFail: int
    is0LdCancel: int
    is0WtFail: int = 0

    def __post_init__(self) -> None:
        for name, width in ISSUE_STATUS_WIDTHS.items():
            _check_width("IssueStatus", name, getattr(self, name), width)

    @classmethod
    def create(cls, **values: Any) -> "IssueStatus":
        _reject_unknown("IssueStatus", values, ISSUE_STATUS_FIELDS)
        _require_present("IssueStatus", values, _STATUS_REQUIRED)
        values.setdefault("is0WtFail", 0)
        return cls(**values)

    def inputs(self) -> Dict[str, int]:
        return {name: int(getattr(self, name)) for name in ISSUE_STATUS_FIELDS}


FLUSH_WIDTHS: Dict[str, int] = {
    "valid": 1,
    "level": 1,
    "robIdx_flag": 1,
    "robIdx_value": 8,
    "robIdx_isFormer": 1,
}

FLUSH_FIELDS: Tuple[str, ...] = ("valid", "level", "robIdx_flag", "robIdx_value", "robIdx_isFormer")
_FLUSH_REQUIRED = ("level", "robIdx_flag", "robIdx_value", "robIdx_isFormer")


@dataclass
class FlushRequest:
    """Cancellation request (control.flush channel); unused payload stays 0."""

    level: int
    robIdx_flag: int
    robIdx_value: int
    robIdx_isFormer: int
    valid: int = 1

    def __post_init__(self) -> None:
        for name, width in FLUSH_WIDTHS.items():
            _check_width("FlushRequest", name, getattr(self, name), width)

    @classmethod
    def create(cls, **values: Any) -> "FlushRequest":
        _reject_unknown("FlushRequest", values, FLUSH_FIELDS)
        _require_present("FlushRequest", values, _FLUSH_REQUIRED)
        values.setdefault("valid", 1)
        return cls(**values)

    def inputs(self) -> Dict[str, int]:
        return {name: int(getattr(self, name)) for name in FLUSH_FIELDS}


EX0_FIELDS = (
    "valid",
    "ctrl_robIdx_flag",
    "ctrl_robIdx_value",
    "ctrl_robIdx_isFormer",
    "ctrl_uopIdx",
    "ctrl_fuType",
    "ctrl_opcode",
    "ctrl_latency",
    "ctrl_pdest",
    "ctrl_sqIdx_first_flag",
    "ctrl_sqIdx_second_flag",
    "ctrl_sqIdx_value",
    "ctrl_src12Rev",
    "data_src_0",
    "bypassCtrl_gpRen_0",
    "bypassCtrl_fpRen_0",
    "bypassCtrl_vpRen_0",
    "bypassCtrl_bypassSource_0_idx",
    "bypassCtrl_bypassDelay_0",
)


@dataclass
class Ex0Uop:
    """Independent expected execution-level uop (R-EX0 / P-EX0-OUTPUT)."""

    valid: int = 0
    ctrl_robIdx_flag: int = 0
    ctrl_robIdx_value: int = 0
    ctrl_robIdx_isFormer: int = 0
    ctrl_uopIdx: int = 0
    ctrl_fuType: int = 0
    ctrl_opcode: int = 0
    ctrl_latency: int = 0
    ctrl_pdest: int = 0
    ctrl_sqIdx_first_flag: int = 0
    ctrl_sqIdx_second_flag: int = 0
    ctrl_sqIdx_value: int = 0
    ctrl_src12Rev: int = 0
    data_src_0: int = 0
    bypassCtrl_gpRen_0: int = 0
    bypassCtrl_fpRen_0: int = 0
    bypassCtrl_vpRen_0: int = 0
    bypassCtrl_bypassSource_0_idx: int = 0
    bypassCtrl_bypassDelay_0: int = 0

    @classmethod
    def forwarded_from(cls, request: IssueRequest, raw_data: int = 0) -> "Ex0Uop":
        """Pure forwarding identity (P-EX0-OUTPUT); no RTL algorithm reused."""
        return cls(
            valid=1,
            ctrl_robIdx_flag=request.robIdx_flag,
            ctrl_robIdx_value=request.robIdx_value,
            ctrl_robIdx_isFormer=request.robIdx_isFormer,
            ctrl_uopIdx=request.uopIdx,
            ctrl_fuType=request.fuType,
            ctrl_opcode=request.opcode,
            ctrl_latency=request.latency,
            ctrl_pdest=request.pdest,
            ctrl_sqIdx_first_flag=request.sqIdx_first_flag,
            ctrl_sqIdx_second_flag=request.sqIdx_second_flag,
            ctrl_sqIdx_value=request.sqIdx_value,
            ctrl_src12Rev=request.src12Rev,
            data_src_0=raw_data,
            bypassCtrl_gpRen_0=request.gpRen,
            bypassCtrl_fpRen_0=request.fpRen,
            bypassCtrl_vpRen_0=request.vpRen,
            bypassCtrl_bypassSource_0_idx=request.bypassSource_idx,
            bypassCtrl_bypassDelay_0=request.bypassDelay,
        )

    def as_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class Acceptance:
    """Outcome of one emitted offer at its sampling edge.

    ``accepted`` is ``None`` while the offer is only driven (not yet sampled) or
    when the entry condition is deferred to a later behaviour (same-cycle
    flush).  A driver call returning is emission, never acceptance.
    """

    uid: int
    emitted: bool
    accepted: bool | None
    cycle: int
    reason: str
