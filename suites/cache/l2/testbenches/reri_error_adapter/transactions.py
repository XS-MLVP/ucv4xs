"""Immutable, validated transactions and cycle snapshots for reri_error_adapter."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Any

TL_OPCODE_WRITE = 0
TL_OPCODE_READ = 4
TL_RESPONSE_OPCODE_WRITE = 0
TL_RESPONSE_OPCODE_READ = 1
MINIMAL_TL_READ_MASK = 0xFF


class TransactionError(ValueError):
    """A transaction cannot be encoded into the exported DUT ports."""


def _require_int(name: str, value: Any, width: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise TransactionError(f"{name} must be an integer, got {value!r}")
    maximum = (1 << width) - 1
    if not 0 <= value <= maximum:
        raise TransactionError(
            f"{name}={value} is outside unsigned {width}-bit range 0..{maximum}"
        )
    return value


@dataclass(frozen=True, slots=True, kw_only=True)
class TlRequest:
    """One explicitly specified TL A offer and paired D-ready value.

    The workspace has no independent TileLink contract. To keep open-domain
    probes from being treated as normal functional stimulus, this type admits
    the minimal normal domain required by the canonical API:

    * opcode is the candidate write (0) or read (4);
    * address is 8-byte aligned and has zero bits [29:12] (OPEN-05);
    * a read uses the full byte mask and canonical zero data;
    * writes may use any 8-bit mask, including zero;
    * all 2-bit size values remain width-valid pass-through candidates while
      the legal TileLink size contract remains OPEN-01.

    All seven fields are required keyword arguments. Unknown or omitted fields
    are rejected at construction rather than filled with implicit zeros.
    """

    opcode: int
    size: int
    source: int
    address: int
    mask: int
    data: int
    d_ready: int

    def __post_init__(self) -> None:
        _require_int("opcode", self.opcode, 4)
        _require_int("size", self.size, 2)
        _require_int("source", self.source, 5)
        _require_int("address", self.address, 30)
        _require_int("mask", self.mask, 8)
        _require_int("data", self.data, 64)
        _require_int("d_ready", self.d_ready, 1)

        if self.opcode not in (TL_OPCODE_WRITE, TL_OPCODE_READ):
            raise TransactionError(
                f"opcode={self.opcode} is outside the minimal API domain "
                "{0, 4}; other opcodes remain OPEN-01 probes"
            )
        if self.address >> 12:
            raise TransactionError(
                f"address=0x{self.address:x} sets bits [29:12], which remain "
                "outside the canonical minimal API domain (OPEN-05)"
            )
        if self.address & 0x7:
            raise TransactionError(
                f"address=0x{self.address:x} is not 8-byte aligned; "
                "alignment semantics remain OPEN-05"
            )
        if self.is_read and self.mask != MINIMAL_TL_READ_MASK:
            raise TransactionError(
                f"read mask=0x{self.mask:02x} is outside the minimal canonical "
                "read domain {0xff}; read-mask semantics remain OPEN-05"
            )
        if self.is_read and self.data != 0:
            raise TransactionError(
                "canonical read requests require data=0; read-data semantics "
                "remain OPEN-01"
            )

    @property
    def is_read(self) -> bool:
        """Whether the candidate DUT classifies this request as a read."""

        return self.opcode == TL_OPCODE_READ

    @property
    def is_write(self) -> bool:
        """Whether the candidate DUT classifies this request as a write."""

        return self.opcode == TL_OPCODE_WRITE

    @property
    def expected_response_opcode(self) -> int:
        """Candidate response opcode derived from the request, not live DUT."""

        return (
            TL_RESPONSE_OPCODE_READ
            if self.is_read
            else TL_RESPONSE_OPCODE_WRITE
        )

    @classmethod
    def read(
        cls,
        *,
        address: int,
        source: int,
        size: int = 2,
        d_ready: int = 1,
    ) -> "TlRequest":
        """Construct a canonical read request with all fields explicit."""

        return cls(
            opcode=TL_OPCODE_READ,
            size=size,
            source=source,
            address=address,
            mask=MINIMAL_TL_READ_MASK,
            data=0,
            d_ready=d_ready,
        )

    @classmethod
    def write(
        cls,
        *,
        address: int,
        data: int,
        source: int,
        size: int = 2,
        mask: int = 0xFF,
        d_ready: int = 1,
    ) -> "TlRequest":
        """Construct a canonical write request with all fields explicit."""

        return cls(
            opcode=TL_OPCODE_WRITE,
            size=size,
            source=source,
            address=address,
            mask=mask,
            data=data,
            d_ready=d_ready,
        )


@dataclass(frozen=True, slots=True, kw_only=True)
class TlResponse:
    """One sampled TL D response."""

    opcode: int
    size: int
    source: int
    data: int

    def __post_init__(self) -> None:
        _require_int("response.opcode", self.opcode, 4)
        _require_int("response.size", self.size, 2)
        _require_int("response.source", self.source, 5)
        _require_int("response.data", self.data, 64)


@dataclass(frozen=True, slots=True, kw_only=True)
class TlExpectedResponse:
    """A full expected D response supplied independently by a test or model."""

    opcode: int
    size: int
    source: int
    data: int

    def __post_init__(self) -> None:
        _require_int("expected.opcode", self.opcode, 4)
        _require_int("expected.size", self.size, 2)
        _require_int("expected.source", self.source, 5)
        _require_int("expected.data", self.data, 64)

    @classmethod
    def for_request(
        cls,
        request: TlRequest,
        *,
        data: int,
    ) -> "TlExpectedResponse":
        """Bind an independently supplied data value to the request identity."""

        if not isinstance(request, TlRequest):
            raise TransactionError(
                f"expected response requires TlRequest, got {type(request).__name__}"
            )
        return cls(
            opcode=request.expected_response_opcode,
            size=request.size,
            source=request.source,
            data=data,
        )


@dataclass(frozen=True, slots=True)
class TlSnapshot:
    """All TL pins sampled at one rising edge."""

    a_ready: int
    a_valid: int
    a_opcode: int
    a_size: int
    a_source: int
    a_address: int
    a_mask: int
    a_data: int
    d_ready: int
    d_valid: int
    d_opcode: int
    d_size: int
    d_source: int
    d_data: int

    def __post_init__(self) -> None:
        for name, width in (
            ("a_ready", 1),
            ("a_valid", 1),
            ("a_opcode", 4),
            ("a_size", 2),
            ("a_source", 5),
            ("a_address", 30),
            ("a_mask", 8),
            ("a_data", 64),
            ("d_ready", 1),
            ("d_valid", 1),
            ("d_opcode", 4),
            ("d_size", 2),
            ("d_source", 5),
            ("d_data", 64),
        ):
            _require_int(name, getattr(self, name), width)

    @property
    def offered(self) -> bool:
        return bool(self.a_valid)

    @property
    def accepted(self) -> bool:
        return bool(self.a_valid and self.a_ready)

    @property
    def response_observed(self) -> bool:
        return bool(self.d_valid)

    @property
    def completed(self) -> bool:
        return bool(self.d_valid and self.d_ready)

    def request(self) -> TlRequest:
        return TlRequest(
            opcode=self.a_opcode,
            size=self.a_size,
            source=self.a_source,
            address=self.a_address,
            mask=self.a_mask,
            data=self.a_data,
            d_ready=self.d_ready,
        )

    def response(self) -> TlResponse:
        return TlResponse(
            opcode=self.d_opcode,
            size=self.d_size,
            source=self.d_source,
            data=self.d_data,
        )


@dataclass(frozen=True, slots=True)
class ErrorEvent:
    """One legal upstream error event for the candidate interface."""

    source: int
    paddr: int
    severity: int
    error_source: int | None = None

    def __post_init__(self) -> None:
        _require_int("source", self.source, 2)
        if self.source > 3:
            raise TransactionError(f"source={self.source} is outside 0..3")
        _require_int("paddr", self.paddr, 48)
        _require_int("severity", self.severity, 2)
        if self.source == 2:
            if self.error_source is not None:
                raise TransactionError(
                    "source 2 has no bits_errorSource port; refusing to invent one"
                )
        elif self.error_source is None:
            raise TransactionError(
                f"source {self.source} requires an explicit error_source bit"
            )
        else:
            _require_int("error_source", self.error_source, 1)


@dataclass(frozen=True, slots=True)
class ErrorInputSnapshot:
    """All error-source input fields sampled at one rising edge."""

    source: int
    valid: int
    paddr: int
    severity: int
    error_source: int | None

    def __post_init__(self) -> None:
        _require_int("source", self.source, 2)
        _require_int("valid", self.valid, 1)
        _require_int("paddr", self.paddr, 48)
        _require_int("severity", self.severity, 2)
        if self.source == 2:
            if self.error_source is not None:
                raise TransactionError("source 2 snapshot cannot contain error_source")
        elif self.error_source is None:
            raise TransactionError(
                f"source {self.source} snapshot requires error_source"
            )
        else:
            _require_int("error_source", self.error_source, 1)


@dataclass(frozen=True, slots=True)
class CycleSnapshot:
    """Immutable same-edge snapshot of every externally relevant channel."""

    sequence: int
    tick: int | None
    tl: TlSnapshot
    errors: tuple[ErrorInputSnapshot, ...]
    nmi: int
    extern_interrupt: int

    def __post_init__(self) -> None:
        if len(self.errors) != 4:
            raise TransactionError(
                f"cycle snapshot requires 4 error sources, got {len(self.errors)}"
            )
        if tuple(item.source for item in self.errors) != (0, 1, 2, 3):
            raise TransactionError("error snapshots must be ordered source 0..3")
        _require_int("nmi", self.nmi, 1)
        _require_int("extern_interrupt", self.extern_interrupt, 1)


class TlTransactionPhase(str, Enum):
    """Explicit lifecycle phase of one single-cycle TL offer."""

    IDLE = "idle"
    OFFERED = "offered"
    ACCEPTED = "accepted"
    RESPONSE_OBSERVED = "response_observed"
    COMPLETED = "completed"


@dataclass(frozen=True, slots=True)
class TlObservation:
    """One TL offer and its immutable same-edge monitor snapshot.

    ``accepted`` is the A handshake, ``response_observed`` is D valid, and
    ``completed`` is the D handshake.  A backpressured response can therefore
    be observed without being completed, while an accepted request without D
    valid remains unsettled for the checker ledger.
    """

    request: TlRequest
    snapshot: TlSnapshot

    def __post_init__(self) -> None:
        if not isinstance(self.request, TlRequest):
            raise TransactionError(
                f"observation request must be TlRequest, got {type(self.request).__name__}"
            )
        if not isinstance(self.snapshot, TlSnapshot):
            raise TransactionError(
                f"observation snapshot must be TlSnapshot, got {type(self.snapshot).__name__}"
            )

    @property
    def offered(self) -> bool:
        return self.snapshot.offered

    @property
    def accepted(self) -> bool:
        return self.snapshot.accepted

    @property
    def response_observed(self) -> bool:
        return self.snapshot.response_observed

    @property
    def completed(self) -> bool:
        return self.snapshot.completed

    @property
    def response(self) -> TlResponse | None:
        """Return an observed D payload even when D is still backpressured."""

        return self.snapshot.response() if self.response_observed else None

    @property
    def completed_response(self) -> TlResponse | None:
        """Return the D payload only after the D handshake completes."""

        return self.response if self.completed else None

    @property
    def phase(self) -> TlTransactionPhase:
        if not self.offered:
            return TlTransactionPhase.IDLE
        if not self.accepted:
            return TlTransactionPhase.OFFERED
        if not self.response_observed:
            return TlTransactionPhase.ACCEPTED
        if not self.completed:
            return TlTransactionPhase.RESPONSE_OBSERVED
        return TlTransactionPhase.COMPLETED

    @property
    def settled(self) -> bool:
        """Whether this offer leaves no accepted-completion debt behind."""

        return not self.accepted or self.completed


__all__ = [
    "CycleSnapshot",
    "ErrorEvent",
    "ErrorInputSnapshot",
    "MINIMAL_TL_READ_MASK",
    "TL_OPCODE_READ",
    "TL_OPCODE_WRITE",
    "TL_RESPONSE_OPCODE_READ",
    "TL_RESPONSE_OPCODE_WRITE",
    "TlExpectedResponse",
    "TlObservation",
    "TlRequest",
    "TlResponse",
    "TlSnapshot",
    "TlTransactionPhase",
    "TransactionError",
]
