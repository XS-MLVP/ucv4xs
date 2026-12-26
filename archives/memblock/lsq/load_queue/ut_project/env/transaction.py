"""Public transaction API types and admission validation for LoadQueue.

The environment exposes four distinct transaction events so a test can tell
them apart:

1. issue_request  - validate and drive one request edge (no acceptance claim)
2. await_acceptance - observe the actual valid/ready handshake (or the explicit
   valid-only contract for channels without a ready peer)
3. receive_response - consume the first response valid event as an immutable
   snapshot, recording the actual sampled width of each sampled field
4. finish - bounded completion check (settled obligations and no extra response)

Independent expected values keep the specification precision from the port
schema in bundle.py; the response object separately records the widths that
were actually bound/sampled for this native DUT.
"""

from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType
from typing import Any, Mapping

from .bundle import CHANNEL_SPECS, ChannelSpec

__all__ = [
    "Acceptance",
    "AcceptanceTimeout",
    "AcceptedRequest",
    "HANDSHAKE_SPECS",
    "HandshakeSpec",
    "IssuedRequest",
    "Request",
    "Response",
    "ResponseTimeout",
    "TransactionValidationError",
    "channel_spec",
    "format_view",
    "handshake_for",
    "resolve_view",
    "validate_request",
]


class TransactionValidationError(ValueError):
    """Raised when a transaction request violates the legal interface schema."""


class AcceptanceTimeout(TimeoutError):
    """Raised when a request is not accepted within the bounded wait."""


class ResponseTimeout(TimeoutError):
    """Raised when no response valid event arrives within the bounded wait."""


@dataclass(frozen=True)
class HandshakeSpec:
    """Candidate interface contract for one input request channel.

    Fields come from docs/spec/verification/LoadQueue.md section 2.4
    (transaction interface table) and docs/spec/design/LoadQueue.md section 2.1
    port list.  RAR query acceptance is req_valid && req_ready and its response
    is resp_valid/resp_bits_nuke; the RAR recording condition and exact latency
    remain inferred candidate requirements (FC-RAR).
    """

    valid_field: str
    ready_view_template: str | None = None
    ready_field: str | None = None
    response_view_template: str | None = None
    response_valid_field: str | None = None
    response_fields: tuple[str, ...] = ()


HANDSHAKE_SPECS: dict[str, HandshakeSpec] = {
    "rarNukeQuery_req": HandshakeSpec(
        valid_field="req_valid",
        ready_view_template="rarNukeQuery_resp_{lane}",
        ready_field="req_ready",
        response_view_template="rarNukeQuery_resp_{lane}",
        response_valid_field="resp_valid",
        response_fields=("resp_valid", "resp_bits_nuke"),
    ),
    "rawNukeQuery_req": HandshakeSpec(
        valid_field="req_valid",
        ready_view_template="rawNukeQuery_resp_{lane}",
        ready_field="req_ready",
        response_view_template=None,
        response_valid_field=None,
        response_fields=(),
    ),
}


@dataclass(frozen=True)
class Request:
    """Validated input request with specification-precision field widths."""

    channel: str
    lane: int | None
    view: str
    payload: Mapping[str, int]
    spec_widths: Mapping[str, int]


@dataclass(frozen=True)
class IssuedRequest:
    """Proof that one request edge was emitted; not an acceptance claim."""

    request: Request
    tick: int
    snapshot: Any


@dataclass(frozen=True)
class Acceptance:
    """Observed handshake result for one issued request."""

    request: Request
    accepted: bool
    tick: int
    handshake: str
    ready_view: str | None
    ready_field: str | None
    ready_value: int | None
    snapshot: Any


@dataclass(frozen=True)
class AcceptedRequest:
    """Ledger-registered accepted transaction with its response obligation."""

    uid: object
    request: Request
    acceptance: Acceptance
    response_view: str | None


@dataclass(frozen=True)
class Response:
    """First response snapshot plus actual sampled widths.

    fields holds the decoded response values from the real snapshot.
    sampled_widths holds the widths actually bound to this native DUT.
    spec_widths holds the specification-precision widths kept separately for
    independent expectations.
    """

    request: Request
    view: str
    tick: int
    fields: Mapping[str, int]
    sampled_widths: Mapping[str, int]
    spec_widths: Mapping[str, int]


def channel_spec(channel: str) -> ChannelSpec:
    """Return the declared channel specification or reject unknown names."""
    for spec in CHANNEL_SPECS:
        if spec.name == channel:
            return spec
    raise TransactionValidationError(f"unknown channel: {channel!r}")


def resolve_view(ports, channel: str, *, direction: str, lane=None):
    """Resolve a channel + lane to one flattened bound view name."""
    spec = channel_spec(channel)
    if spec.direction != direction:
        raise TransactionValidationError(
            f"channel {channel!r} is {spec.direction}, expected {direction}"
        )
    indexed = [item.index for item in spec.lanes]
    if len(spec.lanes) == 1 and spec.lanes[0].index is None:
        if lane is not None:
            raise TransactionValidationError(
                f"channel {channel!r} has one unindexed lane; lane={lane!r} is invalid"
            )
        return channel, None
    if lane is None:
        raise TransactionValidationError(
            f"channel {channel!r} requires lane in {indexed}"
        )
    if lane not in indexed:
        raise TransactionValidationError(
            f"channel {channel!r} has no lane {lane!r}; valid lanes are {indexed}"
        )
    return f"{channel}_{lane}", lane


def validate_request(ports, channel: str, payload, *, lane=None) -> Request:
    """Validate channel, required fields, unknown fields, type and bit range."""
    view, resolved_lane = resolve_view(
        ports, channel, direction="input", lane=lane
    )
    if not isinstance(payload, Mapping):
        raise TransactionValidationError(
            f"request payload for {channel!r} must be a mapping, "
            f"got {type(payload).__name__}"
        )
    schema = ports.view_schema(view)
    payload_keys = set(payload)
    schema_keys = set(schema)
    missing = sorted(schema_keys - payload_keys)
    unknown = sorted(payload_keys - schema_keys, key=repr)
    if missing or unknown:
        raise TransactionValidationError(
            f"{view} payload fields mismatch: missing={missing} unknown={unknown}"
        )
    checked: dict[str, int] = {}
    for field, width in schema.items():
        value = payload[field]
        if type(value) is not int:
            raise TransactionValidationError(
                f"{view}.{field} must be int, got {type(value).__name__}"
            )
        if not 0 <= value < (1 << width):
            raise TransactionValidationError(
                f"{view}.{field}={value!r} out of {width}-bit range [0, {1 << width})"
            )
        checked[field] = value
    return Request(
        channel=channel,
        lane=resolved_lane,
        view=view,
        payload=MappingProxyType(checked),
        spec_widths=MappingProxyType(dict(schema)),
    )


def handshake_for(channel: str, schema: Mapping[str, int]) -> HandshakeSpec:
    """Return the declared handshake contract for one input request channel.

    Channels without an explicit ready/response contract get an explicit
    valid-only acceptance basis; this does not invent a ready signal or a
    response terminal obligation.
    """
    spec = HANDSHAKE_SPECS.get(channel)
    if spec is not None:
        if spec.valid_field not in schema:
            raise TransactionValidationError(
                f"channel {channel!r} declared valid field "
                f"{spec.valid_field!r} is absent from the bound schema"
            )
        return spec
    if "valid" in schema:
        return HandshakeSpec(valid_field="valid")
    if "req_valid" in schema:
        return HandshakeSpec(valid_field="req_valid")
    raise TransactionValidationError(
        f"channel {channel!r} has no known valid field; "
        "confirm its producer contract before issuing a transaction"
    )


def format_view(template: str | None, lane: int | None) -> str | None:
    """Format a lane-indexed peer view template."""
    if template is None:
        return None
    if "{lane}" in template:
        if lane is None:
            raise TransactionValidationError(
                f"view template {template!r} requires a lane"
            )
        return template.format(lane=lane)
    return template
