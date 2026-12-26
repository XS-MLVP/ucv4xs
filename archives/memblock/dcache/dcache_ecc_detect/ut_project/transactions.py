"""Transaction types and basic transaction API contract for DCacheEccDetect.

The DUT is a purely combinational block with no clock, reset, handshake,
ready/valid channel, cancellation or transaction identity.  One stable
evaluation of `(io_encoded, io_valid)` is therefore the unit transaction.  The
basic API keeps the four lifecycle stages explicit and distinct:

* emission (`DetectRequest` / `env.emit`): validate and register one request
  without touching any physical pin;
* acceptance (`env.accept`): apply the legal input vector to the real
  `io_encoded`/`io_valid` pins (no ready/backpressure exists, so a legal
  request is accepted synchronously; at most one accepted transaction may be
  in flight);
* response (`env.respond`): settle the combinational evaluation window and
  capture one immutable snapshot of all three exported outputs;
* completion (`env.complete`): compare that snapshot against the independent
  model expectation, account the obligation and expose the result;
  `env.finish` reconciles every emitted/accepted/responded/completed count.

Validation is explicit and never masks, truncates or zero-fills a field:
constructors reject out-of-range or wrong-typed values, missing required
fields and unknown fields.  Constructors accept keyword fields (standard
dataclass `TypeError` for unknown/missing keyword names); `from_mapping` also
reports missing/unknown field names through `TransactionValidationError`.

Coverage metadata carried on a request describes the stimulus that produced
the request (legal SECDED error domain, flipped encoded bit, history phase,
multi-bit observation parity).  It is validated for range, is never used to
compute the expected DUT result, and never substitutes for the independent
oracle.
"""

from dataclasses import dataclass, field
from typing import Any, Mapping, Optional, Tuple

ENCODED_WIDTH = 22
DATA_WIDTH = 16
ERROR_MASK_WIDTH = 16

# Shared sentinel values matching coverage.py definitions.
NO_SINGLE_ERROR = 22
NOT_HISTORY_SAMPLE = 5
MULTI_NOT_APPLICABLE = 2

# Allowed stimulus metadata domains (aligned with coverage.py).
STIM_NO_ERROR = 0
STIM_DATA_SINGLE = 1
STIM_PARITY_SINGLE = 2
STIM_DOUBLE = 3
STIM_IRREGULAR = 4
STIM_ERROR_DOMAINS = (
    STIM_NO_ERROR,
    STIM_DATA_SINGLE,
    STIM_PARITY_SINGLE,
    STIM_DOUBLE,
    STIM_IRREGULAR,
)

# A -> B -> A -> C -> A history phases plus the non-history sentinel.
HISTORY_PHASES = (0, 1, 2, 3, 4, NOT_HISTORY_SAMPLE)

# Multi-bit open observation parity: even/odd plus not-applicable sentinel.
FLIP_COUNT_PARITIES = (0, 1, MULTI_NOT_APPLICABLE)

# Request field contract used by the basic transaction API.
REQUEST_FIELDS = (
    "encoded",
    "valid",
    "stimulus_error_domain",
    "single_error_bit",
    "history_phase",
    "flip_count_parity",
    "label",
    "context",
)
REQUIRED_REQUEST_FIELDS = ("encoded", "valid")


class TransactionValidationError(ValueError):
    """Raised when a transaction request violates the legal field contract."""


class TransactionLifecycleError(RuntimeError):
    """Raised on an invalid basic-API lifecycle transition or unknown handle."""


class TransactionStage:
    """Explicit lifecycle stages of one basic transaction."""

    EMITTED = "emitted"
    ACCEPTED = "accepted"
    RESPONDED = "responded"
    COMPLETED = "completed"


TRANSACTION_STAGES = (
    TransactionStage.EMITTED,
    TransactionStage.ACCEPTED,
    TransactionStage.RESPONDED,
    TransactionStage.COMPLETED,
)


def _check_bits(name: str, value: int, width: int) -> int:
    if not isinstance(value, int) or isinstance(value, bool):
        raise TypeError(f"{name} must be an int, got {type(value).__name__}")
    limit = 1 << width
    if value < 0 or value >= limit:
        raise ValueError(
            f"{name}={value} out of range for {width}-bit unsigned field; refusing truncation"
        )
    return value


@dataclass(frozen=True)
class DetectRequest:
    """One combinational input vector offered to io_encoded/io_valid."""

    encoded: int
    valid: int
    stimulus_error_domain: int = STIM_NO_ERROR
    single_error_bit: int = NO_SINGLE_ERROR
    history_phase: int = NOT_HISTORY_SAMPLE
    flip_count_parity: int = MULTI_NOT_APPLICABLE
    label: Optional[str] = None
    context: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self):
        _check_bits("encoded", self.encoded, ENCODED_WIDTH)
        _check_bits("valid", self.valid, 1)
        if not isinstance(self.stimulus_error_domain, int) or isinstance(
            self.stimulus_error_domain, bool
        ):
            raise TypeError(
                "stimulus_error_domain must be an int, got "
                f"{type(self.stimulus_error_domain).__name__}"
            )
        if self.stimulus_error_domain not in STIM_ERROR_DOMAINS:
            raise ValueError(
                f"stimulus_error_domain={self.stimulus_error_domain} not in "
                f"{STIM_ERROR_DOMAINS}"
            )
        if not isinstance(self.single_error_bit, int) or isinstance(
            self.single_error_bit, bool
        ):
            raise TypeError("single_error_bit must be an int")
        if self.single_error_bit < 0 or self.single_error_bit > NO_SINGLE_ERROR:
            raise ValueError(
                f"single_error_bit={self.single_error_bit} not in [0, {NO_SINGLE_ERROR}]"
            )
        if not isinstance(self.history_phase, int) or isinstance(
            self.history_phase, bool
        ):
            raise TypeError("history_phase must be an int")
        if self.history_phase not in HISTORY_PHASES:
            raise ValueError(
                f"history_phase={self.history_phase} not in {HISTORY_PHASES}"
            )
        if not isinstance(self.flip_count_parity, int) or isinstance(
            self.flip_count_parity, bool
        ):
            raise TypeError("flip_count_parity must be an int")
        if self.flip_count_parity not in FLIP_COUNT_PARITIES:
            raise ValueError(
                f"flip_count_parity={self.flip_count_parity} not in "
                f"{FLIP_COUNT_PARITIES}"
            )
        if self.label is not None:
            if not isinstance(self.label, str):
                raise TypeError(
                    f"label must be str or None, got {type(self.label).__name__}"
                )
            if not self.label.strip():
                raise ValueError("label must be a non-empty string when provided")
        if not isinstance(self.context, Mapping):
            raise TypeError(
                f"context must be a Mapping, got {type(self.context).__name__}"
            )

    @classmethod
    def from_mapping(cls, fields: Mapping[str, Any]) -> "DetectRequest":
        """Build a request from a field mapping, rejecting missing/unknown keys.

        Required fields are `encoded` and `valid`; all other fields are the
        documented optional stimulus metadata.  Unknown keys are rejected
        rather than ignored so a typo cannot silently change the transaction.
        """
        if not isinstance(fields, Mapping):
            raise TransactionValidationError(
                f"request fields must be a mapping, got {type(fields).__name__}"
            )
        keys = set(fields.keys())
        unknown = sorted(str(key) for key in keys - set(REQUEST_FIELDS))
        if unknown:
            raise TransactionValidationError(
                "unknown request field(s): " + ", ".join(unknown)
            )
        missing = [name for name in REQUIRED_REQUEST_FIELDS if name not in fields]
        if missing:
            raise TransactionValidationError(
                "missing required request field(s): " + ", ".join(missing)
            )
        return cls(**dict(fields))


@dataclass(frozen=True)
class DetectResponse:
    """Observed combinational DUT result for one DetectRequest."""

    request: DetectRequest
    error_mask: int
    correctable: int
    uncorrectable: int

    def __post_init__(self):
        if not isinstance(self.request, DetectRequest):
            raise TypeError(
                "response request must be a DetectRequest, got "
                f"{type(self.request).__name__}"
            )
        _check_bits("error_mask", self.error_mask, ERROR_MASK_WIDTH)
        _check_bits("correctable", self.correctable, 1)
        _check_bits("uncorrectable", self.uncorrectable, 1)


@dataclass(frozen=True)
class ExpectedResult:
    """Independent model expectation for one request (inferred SECDED oracle)."""

    error_mask: int
    correctable: int
    uncorrectable: int

    def __post_init__(self):
        _check_bits("error_mask", self.error_mask, ERROR_MASK_WIDTH)
        _check_bits("correctable", self.correctable, 1)
        _check_bits("uncorrectable", self.uncorrectable, 1)


@dataclass(frozen=True)
class CheckOutcome:
    """Result of comparing one independent expectation with observed pins."""

    request: DetectRequest
    expected: ExpectedResult
    actual: DetectResponse
    compared_fields: Tuple[str, ...] = (
        "error_mask",
        "correctable",
        "uncorrectable",
    )
    ok: bool = True


@dataclass(frozen=True)
class EvaluationSample:
    """Immutable single-window sample consumed by checker and coverage."""

    request: DetectRequest
    actual: DetectResponse
    expected: ExpectedResult
    outcome: CheckOutcome


@dataclass
class TransactionHandle:
    """Lifecycle handle for one basic transaction.

    The environment creates the handle during emission and is the only owner
    of state transitions: emitted -> accepted -> responded -> completed.
    Callers may inspect the stage and the snapshots recorded at each stage.
    """

    transaction_id: int
    request: DetectRequest
    stage: str = TransactionStage.EMITTED
    response: Optional[DetectResponse] = None
    expected: Optional[ExpectedResult] = None
    outcome: Optional[CheckOutcome] = None
    sample: Optional[EvaluationSample] = None

    @property
    def accepted(self) -> bool:
        return self.stage in (
            TransactionStage.ACCEPTED,
            TransactionStage.RESPONDED,
            TransactionStage.COMPLETED,
        )

    @property
    def responded(self) -> bool:
        return self.stage in (
            TransactionStage.RESPONDED,
            TransactionStage.COMPLETED,
        )

    @property
    def completed(self) -> bool:
        return self.stage == TransactionStage.COMPLETED

    @property
    def outstanding(self) -> bool:
        return self.stage != TransactionStage.COMPLETED
