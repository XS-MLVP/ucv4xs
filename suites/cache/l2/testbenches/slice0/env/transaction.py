"""Public transaction contracts for the Slice verification environment.

The environment owns physical timing.  Tests use these values to distinguish an
emitted request, an accepted request, a returned response, and final closure.
Response values retain the width that was actually sampled, while independent
expectations retain the full staged-RTL port width.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Any, Mapping

from .bundle import CHANNEL_SPECS
from .checker import SliceChecker
from .model import ARequest


class TransactionContractError(RuntimeError):
    """The public API was used outside its declared transaction contract."""


class ResponseTimeoutError(TimeoutError):
    """An accepted request did not return a response inside its cycle budget."""


_REQUEST_CHANNEL_ALIASES = MappingProxyType(
    {
        "a": "a_input",
        "a_input": "a_input",
        "c": "c_input",
        "c_input": "c_input",
        "prefetch_req": "prefetch_req",
        "rx_snp": "rx_snp",
    }
)


def request_channel(channel: str) -> str:
    """Resolve a public request-channel alias to its bound channel name."""
    try:
        return _REQUEST_CHANNEL_ALIASES[channel]
    except KeyError as exc:
        raise KeyError(f"unknown request channel {channel!r}") from exc


def request_payload_fields(channel: str) -> tuple[str, ...]:
    """Return the exact payload fields accepted by a request channel."""
    channel_name = request_channel(channel)
    return tuple(
        name for name in CHANNEL_SPECS[channel_name] if name != "valid"
    )


def validate_fields(
    channel: str,
    values: Mapping[str, Any],
    *,
    include_valid: bool = False,
) -> Mapping[str, int]:
    """Validate exact field membership, integer type, and port-width range.

    Missing and unknown fields are errors, never implicit zeroes.  The result
    is an immutable mapping suitable for a transaction snapshot.
    """
    if channel not in CHANNEL_SPECS:
        raise KeyError(f"unknown channel {channel!r}")
    if not isinstance(values, Mapping):
        raise TypeError("transaction fields must be a mapping")
    specs = CHANNEL_SPECS[channel]
    expected = {
        name: spec
        for name, spec in specs.items()
        if include_valid or name != "valid"
    }
    supplied = dict(values)
    unknown = set(supplied) - set(expected)
    missing = set(expected) - set(supplied)
    if unknown:
        raise KeyError(f"{channel} has unknown fields: {sorted(unknown)}")
    if missing:
        raise KeyError(f"{channel} is missing fields: {sorted(missing)}")
    for name, spec in expected.items():
        value = supplied[name]
        if type(value) is not int or not 0 <= value < (1 << spec.width):
            raise ValueError(
                f"{channel}.{name}={value!r} does not fit {spec.width} bits"
            )
    return MappingProxyType(supplied)


@dataclass(frozen=True)
class ValidatedRequest:
    """An exact, width-checked request payload with an optional UID."""

    channel: str
    fields: Mapping[str, int]
    uid: str | None = None

    def payload(self) -> dict[str, int]:
        return dict(self.fields)


def normalize_request(
    channel: str,
    request: Any,
    *,
    uid: str | None = None,
) -> ValidatedRequest:
    """Accept a typed request or mapping and validate it without filling gaps."""
    channel_name = request_channel(channel)
    if isinstance(request, Mapping):
        supplied = dict(request)
        source_uid = None
    else:
        payload = getattr(request, "payload", None)
        if not callable(payload):
            raise TypeError(
                "request must be a mapping or expose a callable payload()"
            )
        raw_payload = payload()
        if not isinstance(raw_payload, Mapping):
            raise TypeError("request.payload() must return a mapping")
        supplied = dict(raw_payload)
        source_uid = getattr(request, "uid", None)

    expected = request_payload_fields(channel_name)
    unknown = set(supplied) - set(expected)
    missing = set(expected) - set(supplied)
    if unknown:
        raise KeyError(f"{channel_name} has unknown fields: {sorted(unknown)}")
    if missing:
        raise KeyError(f"{channel_name} is missing fields: {sorted(missing)}")
    fields = validate_fields(channel_name, supplied, include_valid=False)

    selected_uid = source_uid if uid is None else uid
    if source_uid is not None and uid is not None and source_uid != uid:
        raise ValueError(
            f"request UID {source_uid!r} conflicts with explicit UID {uid!r}"
        )
    if selected_uid is not None and (
        not isinstance(selected_uid, str) or not selected_uid
    ):
        raise ValueError("request UID must be a non-empty string")
    return ValidatedRequest(
        channel=channel_name,
        fields=fields,
        uid=selected_uid,
    )


@dataclass
class EmittedTransaction:
    """Handle returned after a request has been offered to its driver.

    Emission is intentionally not acceptance.  ``state`` remains ``emitted``
    until the real valid/ready handshake is observed and ``wait_accepted``
    completes.
    """

    uid: str
    channel: str
    request: ValidatedRequest
    offered_tick: int | None
    _acceptance_task: asyncio.Task[Any] = field(repr=False, compare=False)

    @property
    def emitted(self) -> bool:
        return True

    @property
    def accepted(self) -> bool:
        if not self._acceptance_task.done() or self._acceptance_task.cancelled():
            return False
        return self._acceptance_task.exception() is None

    @property
    def state(self) -> str:
        if not self._acceptance_task.done():
            return "emitted"
        if self._acceptance_task.cancelled():
            return "cancelled"
        if self._acceptance_task.exception() is not None:
            return "failed"
        return "accepted"

    async def wait_accepted(self) -> Any:
        """Wait for the driver-observed acceptance event."""
        return await self._acceptance_task


@dataclass(frozen=True)
class SampledResponse:
    """One immutable response snapshot with observed and spec widths separated."""

    uid: str
    channel: str
    response_channel: str
    completion_tick: int
    values: Mapping[str, int | None]
    observed_widths: Mapping[str, int]
    spec_widths: Mapping[str, int]
    unknown_fields: tuple[str, ...]
    snapshot: Mapping[str, Any] = field(repr=False, compare=False)

    @classmethod
    def from_snapshot(
        cls,
        *,
        uid: str,
        channel: str,
        response_channel: str,
        completion_tick: int,
        snapshot: Mapping[str, Any],
    ) -> "SampledResponse":
        if response_channel not in CHANNEL_SPECS:
            raise KeyError(f"unknown response channel {response_channel!r}")
        values: dict[str, int | None] = {}
        observed_widths: dict[str, int] = {}
        spec_widths: dict[str, int] = {}
        unknown_fields: list[str] = []
        for name, spec in CHANNEL_SPECS[response_channel].items():
            try:
                logic = snapshot[name]
            except KeyError as exc:
                raise TransactionContractError(
                    f"{response_channel} snapshot is missing {name!r}"
                ) from exc
            width = int(getattr(logic, "width", -1))
            if width < 0:
                raise TransactionContractError(
                    f"{response_channel}.{name} has no sampled width"
                )
            observed_widths[name] = width
            spec_widths[name] = spec.width
            try:
                values[name] = int(logic.as_int())
            except (TypeError, ValueError):
                values[name] = None
                unknown_fields.append(name)
        return cls(
            uid=uid,
            channel=channel,
            response_channel=response_channel,
            completion_tick=int(completion_tick),
            values=MappingProxyType(values),
            observed_widths=MappingProxyType(observed_widths),
            spec_widths=MappingProxyType(spec_widths),
            unknown_fields=tuple(unknown_fields),
            snapshot=MappingProxyType(dict(snapshot)),
        )

    @property
    def width_violations(self) -> Mapping[str, tuple[int, int]]:
        """Fields whose sampled width differs from the independent spec width."""
        return MappingProxyType(
            {
                name: (self.observed_widths[name], spec_width)
                for name, spec_width in self.spec_widths.items()
                if self.observed_widths.get(name) != spec_width
            }
        )

    def observed(self, field: str) -> int | None:
        return self.values.get(field)


@dataclass(frozen=True)
class ResponseExpectation:
    """Independent response criterion derived from accepted input and spec widths."""

    uid: str
    response_channel: str
    expected_values: Mapping[str, int]
    spec_widths: Mapping[str, int]
    check_id: str = "M-API-RESPONSE"

    def verify(self, response: SampledResponse) -> None:
        """Compare identity, resolved values, and full-spec sampled widths."""
        checker = SliceChecker(self.check_id)
        checker.check(
            expected={
                "uid": self.uid,
                "response_channel": self.response_channel,
            },
            actual={
                "uid": response.uid,
                "response_channel": response.response_channel,
            },
        )
        expected_values = dict(self.expected_values)
        actual_values = {
            name: response.observed(name) for name in expected_values
        }
        checker.check(expected=expected_values, actual=actual_values)
        checker.check(
            expected=dict(self.spec_widths),
            actual={
                name: response.observed_widths.get(name)
                for name in self.spec_widths
            },
        )


def expectation_from_accepted(accepted: Any) -> ResponseExpectation:
    """Build a minimal response criterion from accepted history only.

    For D completion, the independently known obligation is the accepted
    source identity.  Opcode, data, and sink semantics remain OPEN until an
    external contract exists, so this criterion deliberately does not invent
    values for them.  All D fields still retain their full spec width.
    """
    record = getattr(accepted, "record", None)
    if record is None or not getattr(record, "uid", None):
        raise TypeError("accepted transaction has no request record")
    route = getattr(record, "route", None)
    if route == "d":
        response_channel = "d_output"
        source = getattr(record, "source", None)
        if source is None:
            raise TransactionContractError(
                f"request {record.uid!r} has no observable source identity"
            )
        expected_values = {"valid": 1, "bits_source": int(source)}
        check_id = "M-API-D-IDENTITY"
    elif route == "prefetch_resp":
        response_channel = "prefetch_resp"
        expected_values = {"valid": 1}
        check_id = "M-API-PFRESP-IDENTITY"
    else:
        raise TransactionContractError(
            f"route {route!r} has no bounded completion criterion in this API"
        )
    spec_widths = {
        name: spec.width
        for name, spec in CHANNEL_SPECS[response_channel].items()
    }
    return ResponseExpectation(
        uid=str(record.uid),
        response_channel=response_channel,
        expected_values=MappingProxyType(expected_values),
        spec_widths=MappingProxyType(spec_widths),
        check_id=check_id,
    )


def minimal_a_request(
    *,
    uid: str = "api-minimal-a",
    source: int = 0x2A,
    address: int = 0x40,
) -> ARequest:
    """Return the candidate minimum legal A transaction for basic API tests."""
    return ARequest(
        uid=uid,
        opcode=4,
        param=0,
        size=5,
        source=source,
        address=address,
        user_reqSource=0,
        user_alias=0,
        user_vaddr=0,
        user_needHint=0,
        corrupt=0,
    )


__all__ = [
    "EmittedTransaction",
    "ResponseExpectation",
    "ResponseTimeoutError",
    "SampledResponse",
    "TransactionContractError",
    "ValidatedRequest",
    "expectation_from_accepted",
    "minimal_a_request",
    "normalize_request",
    "request_channel",
    "request_payload_fields",
    "validate_fields",
]
