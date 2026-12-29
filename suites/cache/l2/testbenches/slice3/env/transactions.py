"""Validated transaction values and lifecycle records for the ``Slice_3`` DUT.

The hardware pins belong to :mod:`ut_project.env`.  Tests consume these values
through the environment's public methods and never write a Picker pin directly.
Sampled D-channel widths are stored on :class:`DResponse`; an independent
:class:`DExpectation` always retains the widths declared by the interface
contract, so a truncated observation cannot silently weaken an expectation.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from types import MappingProxyType
from typing import Any, Mapping


A_REQUEST_FIELD_WIDTHS: Mapping[str, int] = MappingProxyType(
    {
        "opcode": 4,
        "param": 3,
        "size": 3,
        "source": 8,
        "address": 48,
        "user_reqSource": 5,
        "user_alias": 2,
        "user_vaddr": 44,
        "user_needHint": 1,
        "echo_isKeyword": 1,
        "corrupt": 1,
    }
)

D_RESPONSE_FIELD_WIDTHS: Mapping[str, int] = MappingProxyType(
    {
        "opcode": 4,
        "param": 2,
        "source": 8,
        "sink": 8,
        "denied": 1,
        "echo_isKeyword": 1,
        "data": 256,
        "corrupt": 1,
    }
)

# A-channel TileLink opcodes occupy 0..7; size 0..6 covers the 64-byte L2 line.
_LEGAL_A_OPCODES = frozenset(range(8))
_MAX_A_SIZE = 6

MINIMAL_LEGAL_GET_FIELDS: Mapping[str, int] = MappingProxyType(
    {
        "opcode": 4,
        "param": 0,
        "size": 3,
        "source": 0x23,
        "address": 0x0000000000002000,
        "user_reqSource": 0,
        "user_alias": 0,
        "user_vaddr": 0,
        "user_needHint": 0,
        "echo_isKeyword": 0,
        "corrupt": 0,
    }
)


class TransactionValidationError(ValueError):
    """A public request or expectation violates its declared contract."""


class DuplicateSourceError(TransactionValidationError):
    """A producer reused an A-channel source before its prior request settled."""


class ResponseIdentityError(TransactionValidationError):
    """A D response does not belong to the request it was matched against."""


class InvalidTransactionStateError(RuntimeError):
    """A transaction operation was requested in the wrong lifecycle phase."""


class OutstandingTransactionsError(RuntimeError):
    """The environment still owns transactions when finish was requested."""


class TransactionState(str, Enum):
    """Observable phases of one accepted-request obligation."""

    OFFERED = "offered"
    ACCEPTED = "accepted"
    RESPONDED = "responded"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


def _freeze(values: Mapping[str, int]) -> Mapping[str, int]:
    return MappingProxyType(dict(values))


def _validate_unsigned_fields(
    kind: str,
    values: Mapping[str, Any],
    widths: Mapping[str, int],
) -> dict[str, int]:
    if not isinstance(values, Mapping):
        raise TypeError(f"{kind} must be a mapping")

    required = set(widths)
    supplied = set(values)
    missing = sorted(required - supplied)
    extra = sorted(supplied - required)
    if missing or extra:
        raise TransactionValidationError(
            f"invalid {kind} fields: missing={missing}, extra={extra}"
        )

    normalized: dict[str, int] = {}
    for name, width in widths.items():
        value = values[name]
        if type(value) is not int:
            raise TransactionValidationError(
                f"{kind} field {name!r} must be an int, got {type(value).__name__}"
            )
        maximum = (1 << width) - 1
        if not 0 <= value <= maximum:
            raise TransactionValidationError(
                f"{kind} field {name!r}={value!r} is outside the "
                f"{width}-bit unsigned range 0..{maximum}"
            )
        normalized[name] = value
    return normalized


@dataclass(frozen=True)
class ARequest:
    """An immutable, contract-validated TileLink A request."""

    opcode: int
    param: int
    size: int
    source: int
    address: int
    user_reqSource: int
    user_alias: int
    user_vaddr: int
    user_needHint: int
    corrupt: int
    echo_isKeyword: int = 0

    @classmethod
    def from_mapping(cls, request: Mapping[str, Any]) -> "ARequest":
        values = _validate_unsigned_fields(
            "A request", {"echo_isKeyword": 0, **request} if isinstance(request, Mapping) else request, A_REQUEST_FIELD_WIDTHS
        )

        opcode = values["opcode"]
        if opcode not in _LEGAL_A_OPCODES:
            raise TransactionValidationError(
                f"A request field 'opcode'={opcode} is reserved; "
                f"legal TileLink A opcodes are 0..7"
            )

        size = values["size"]
        if size > _MAX_A_SIZE:
            raise TransactionValidationError(
                f"A request field 'size'={size} exceeds the 64-byte L2 line"
            )

        address = values["address"]
        alignment = 1 << size
        if address & (alignment - 1):
            raise TransactionValidationError(
                f"A request address {address:#x} is not aligned to "
                f"1 << size ({alignment} bytes)"
            )

        return cls(**values)

    def to_mapping(self) -> dict[str, int]:
        return {name: getattr(self, name) for name in A_REQUEST_FIELD_WIDTHS}


def minimal_legal_get() -> ARequest:
    """Return the shared minimum legal cold-Get stimulus from the spec."""

    return ARequest.from_mapping(MINIMAL_LEGAL_GET_FIELDS)


@dataclass(frozen=True)
class DExpectation:
    """Independent D-channel fields and the full widths required by the spec."""

    fields: Mapping[str, int]
    widths: Mapping[str, int] = field(
        default_factory=lambda: _freeze(D_RESPONSE_FIELD_WIDTHS)
    )

    def __post_init__(self) -> None:
        normalized_fields = _validate_unsigned_fields(
            "expected D response", self.fields, D_RESPONSE_FIELD_WIDTHS
        )
        normalized_widths = _validate_unsigned_fields(
            "expected D width", self.widths, D_RESPONSE_FIELD_WIDTHS
        )
        if normalized_widths != dict(D_RESPONSE_FIELD_WIDTHS):
            raise TransactionValidationError(
                "expected D widths must retain the declared interface widths; "
                "sampled widths belong on DResponse"
            )
        object.__setattr__(self, "fields", _freeze(normalized_fields))
        object.__setattr__(self, "widths", _freeze(normalized_widths))

    @classmethod
    def from_fields(cls, fields: Mapping[str, Any]) -> "DExpectation":
        return cls(fields=fields)

    def comparable(self) -> dict[str, dict[str, int]]:
        return {
            "fields": dict(self.fields),
            "widths": dict(self.widths),
        }


@dataclass(frozen=True)
class DResponse:
    """One immutable D-channel handshake with its actual sampled widths."""

    fields: Mapping[str, int]
    widths: Mapping[str, int]
    tick: int | None = None

    def __post_init__(self) -> None:
        normalized_fields = _validate_unsigned_fields(
            "sampled D response", self.fields, D_RESPONSE_FIELD_WIDTHS
        )
        if not isinstance(self.widths, Mapping):
            raise TypeError("sampled D widths must be a mapping")
        normalized_widths: dict[str, int] = {}
        for name in D_RESPONSE_FIELD_WIDTHS:
            if name not in self.widths:
                raise TransactionValidationError(
                    f"sampled D widths are missing field {name!r}"
                )
            width = self.widths[name]
            if type(width) is not int or width < 1:
                raise TransactionValidationError(
                    f"sampled D width {name!r} must be a positive int"
                )
            normalized_widths[name] = width
        extra_widths = sorted(set(self.widths) - set(D_RESPONSE_FIELD_WIDTHS))
        if extra_widths:
            raise TransactionValidationError(
                f"sampled D widths contain unknown fields={extra_widths}"
            )
        object.__setattr__(self, "fields", _freeze(normalized_fields))
        object.__setattr__(self, "widths", _freeze(normalized_widths))

    @classmethod
    def from_snapshot(cls, snapshot: Mapping[str, Any]) -> "DResponse":
        if not isinstance(snapshot, Mapping):
            raise TypeError("D snapshot must be a mapping")
        missing = sorted(set(D_RESPONSE_FIELD_WIDTHS) - set(snapshot))
        if missing:
            raise TransactionValidationError(
                f"D snapshot is missing fields={missing}"
            )

        fields: dict[str, int] = {}
        widths: dict[str, int] = {}
        for name in D_RESPONSE_FIELD_WIDTHS:
            value = snapshot[name]
            as_int = getattr(value, "as_int", None)
            if as_int is None:
                raise TypeError(
                    f"D snapshot field {name!r} does not provide as_int()"
                )
            fields[name] = int(as_int())
            width = getattr(value, "width", None)
            if width is None:
                raise TypeError(
                    f"D snapshot field {name!r} does not expose its sampled width"
                )
            widths[name] = int(width)
        return cls(fields=fields, widths=widths)

    def comparable(self) -> dict[str, dict[str, int]]:
        return {
            "fields": dict(self.fields),
            "widths": dict(self.widths),
        }


class ARequestHandle:
    """Mutable lifecycle record owned and advanced only by the environment."""

    _TRANSITIONS = {
        TransactionState.OFFERED: frozenset(
            {TransactionState.ACCEPTED, TransactionState.CANCELLED}
        ),
        TransactionState.ACCEPTED: frozenset({TransactionState.RESPONDED}),
        TransactionState.RESPONDED: frozenset({TransactionState.COMPLETED}),
    }

    def __init__(
        self,
        uid: int,
        request: ARequest,
        acceptance: Any,
    ) -> None:
        self.uid = uid
        self.request = request
        self._acceptance = acceptance
        self.accepted_event: Any = None
        self.accepted_tick: int | None = None
        self.response: DResponse | None = None
        self.completed_tick: int | None = None
        self.cancel_reason: str | None = None
        self.mismatched_responses: list[DResponse] = []
        self.state = TransactionState.OFFERED
        self.history: tuple[TransactionState, ...] = (self.state,)

    @property
    def tick(self) -> int | None:
        """Backward-compatible acceptance tick for ``await env.send_a``."""

        return self.accepted_tick

    @property
    def outstanding(self) -> bool:
        return self.state in {
            TransactionState.OFFERED,
            TransactionState.ACCEPTED,
            TransactionState.RESPONDED,
        }

    def _transition(
        self,
        new_state: TransactionState,
        *,
        reason: str | None = None,
    ) -> None:
        allowed = self._TRANSITIONS.get(self.state, frozenset())
        if new_state not in allowed:
            detail = f" ({reason})" if reason else ""
            raise InvalidTransactionStateError(
                f"transaction {self.uid} cannot transition "
                f"{self.state.value}->{new_state.value}{detail}"
            )
        self.state = new_state
        self.history = (*self.history, new_state)

    def _mark_accepted(self, event: Any) -> None:
        if self.state is not TransactionState.OFFERED:
            raise InvalidTransactionStateError(
                f"transaction {self.uid} acceptance was delivered in "
                f"{self.state.value}"
            )
        self._transition(TransactionState.ACCEPTED)
        self.accepted_event = event
        self.accepted_tick = getattr(event, "tick", None)

    def _mark_responded(self, response: DResponse) -> None:
        if self.state is not TransactionState.ACCEPTED:
            raise InvalidTransactionStateError(
                f"transaction {self.uid} response arrived in {self.state.value}"
            )
        response_source = response.fields["source"]
        if response_source != self.request.source:
            self.mismatched_responses.append(response)
            raise ResponseIdentityError(
                f"transaction {self.uid} requested source "
                f"{self.request.source:#x}, received {response_source:#x}"
            )
        self._transition(TransactionState.RESPONDED)
        self.response = response

    def _mark_completed(self) -> None:
        if self.state is not TransactionState.RESPONDED or self.response is None:
            raise InvalidTransactionStateError(
                f"transaction {self.uid} cannot finish in {self.state.value}"
            )
        self._transition(TransactionState.COMPLETED)
        self.completed_tick = self.response.tick

    def _mark_cancelled(self, reason: str) -> None:
        self._transition(TransactionState.CANCELLED, reason=reason)
        self.cancel_reason = reason


class TransactionLedger:
    """Own transaction identity, admission checks, and settlement accounting."""

    def __init__(self) -> None:
        self._next_uid = 0
        self._records: dict[int, ARequestHandle] = {}
        self.unmatched_responses: list[DResponse] = []

    def validate_new_source(self, source: int) -> None:
        duplicate = next(
            (
                record
                for record in self._records.values()
                if record.request.source == source and record.outstanding
            ),
            None,
        )
        if duplicate is not None:
            raise DuplicateSourceError(
                f"A source {source:#x} is already owned by "
                f"transaction {duplicate.uid} in state {duplicate.state.value}"
            )

    def offer(self, request: ARequest, acceptance: Any) -> ARequestHandle:
        self.validate_new_source(request.source)

        uid = self._next_uid
        self._next_uid += 1
        record = ARequestHandle(uid, request, acceptance)
        self._records[uid] = record
        return record

    def record_unmatched(self, response: DResponse) -> None:
        self.unmatched_responses.append(response)

    @property
    def records(self) -> tuple[ARequestHandle, ...]:
        return tuple(self._records.values())

    @property
    def outstanding(self) -> tuple[ARequestHandle, ...]:
        return tuple(record for record in self.records if record.outstanding)

    def counts(self) -> dict[str, int]:
        records = self.records
        return {
            "offered": sum(
                record.history[0] is TransactionState.OFFERED
                for record in records
            ),
            "accepted": sum(
                TransactionState.ACCEPTED in record.history
                for record in records
            ),
            "responded": sum(
                TransactionState.RESPONDED in record.history
                for record in records
            ),
            "completed": sum(
                record.state is TransactionState.COMPLETED for record in records
            ),
            "cancelled": sum(
                record.state is TransactionState.CANCELLED for record in records
            ),
            "outstanding": len(self.outstanding),
            "unmatched_responses": len(self.unmatched_responses),
        }

    def finish(self) -> dict[str, int]:
        outstanding = self.outstanding
        if outstanding:
            detail = ", ".join(
                f"uid={record.uid}:{record.state.value}"
                for record in outstanding
            )
            raise OutstandingTransactionsError(
                f"cannot finish with outstanding transactions: {detail}"
            )
        if self.unmatched_responses:
            ticks = [response.tick for response in self.unmatched_responses]
            raise OutstandingTransactionsError(
                "cannot finish with unmatched D responses at ticks "
                f"{ticks}"
            )
        return self.counts()


__all__ = [
    "ARequest",
    "ARequestHandle",
    "A_REQUEST_FIELD_WIDTHS",
    "D_RESPONSE_FIELD_WIDTHS",
    "DExpectation",
    "DResponse",
    "DuplicateSourceError",
    "InvalidTransactionStateError",
    "MINIMAL_LEGAL_GET_FIELDS",
    "OutstandingTransactionsError",
    "ResponseIdentityError",
    "TransactionLedger",
    "TransactionState",
    "TransactionValidationError",
    "minimal_legal_get",
]
