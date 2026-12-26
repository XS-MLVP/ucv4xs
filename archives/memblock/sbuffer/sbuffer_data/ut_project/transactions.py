"""Transaction records and public transaction API for the SbufferData DUT.

The SbufferData interface is Valid-only (no ready): a write/flush request is
accepted at every rising clock edge where its valid bit is set, and a valid
request commits on the following rising edge (fixed two-edge latency: capture
at edge T, commit at edge T+1).

The public API separates four events that are easy to confuse:

* **issue** - `send` / `send_write` / `send_flush` / `send_cycle` drive one
  cycle request and return a `RequestTicket` (issue edge and acceptance flag).
* **accepted** - `wait_accepted` reports the Valid-only acceptance decision for
  that ticket (valid=1 at the capture edge means accepted; no ready exists).
* **response** - `wait_response` returns the `Response` snapshot from the commit
  edge.  The response records the actual readable width of every sampled
  output leaf, while `Response.expected` keeps the independent model value at
  specification precision (8-bit data bytes, 1-bit mask bits).
* **completion** - `finish` verifies that no captured obligation or unreturned
  response remains, optionally observes idle cycles, and returns a
  `Completion` record.

Field validation happens at the construction/API boundary.  Missing fields,
unknown fields, wrong types, and out-of-range values fail before any DUT pin
is driven; fields are never silently zero-filled.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping

from toffee import ScoreboardIncompleteError

ROWS = 16
LANES = 4
BYTES = 16
FULL_MASK = (1 << 16) - 1
DATA_MASK = (1 << 128) - 1
OFFSET_MASK = (1 << 44) - 1

WRITE_FIELDS = ("valid", "wvec", "mask", "data", "vword_offset", "wline")
FLUSH_FIELDS = ("valid", "wvec")
CYCLE_FIELDS = ("write0", "write1", "flush")
CHANNEL_NAMES = ("write0", "write1", "flush")


def _require_int(name: str, value: int, low: int, high: int) -> int:
    if isinstance(value, bool):
        value = int(value)
    if type(value) is not int:
        raise TypeError(f"{name} must be int, got {type(value).__name__}")
    if not low <= value <= high:
        raise ValueError(f"{name}={value} outside [{low}, {high}]")
    return value


def _strict_fields(
    kind: str, fields: Mapping[str, Any], required: tuple[str, ...]
) -> dict[str, Any]:
    """Validate an input mapping: reject unknown keys and missing keys."""
    if not isinstance(fields, Mapping):
        raise TypeError(f"{kind} fields must be a mapping, got {type(fields).__name__}")
    keys = set(fields)
    required_set = set(required)
    unknown = sorted(keys - required_set)
    missing = sorted(required_set - keys)
    if unknown:
        raise ValueError(f"{kind} has unknown field(s): {unknown}")
    if missing:
        raise ValueError(f"{kind} is missing required field(s): {missing}")
    return {name: fields[name] for name in required}


def _collect_fields(kind: str, fields: Mapping[str, Any] | None, kwargs: Mapping[str, Any]) -> Mapping[str, Any]:
    if fields is not None:
        if kwargs:
            raise ValueError(
                f"{kind}: provide either a 'fields' mapping or keyword fields, not both"
            )
        return fields
    return kwargs


@dataclass(frozen=True)
class WriteRequest:
    """One cycle of a writeReq channel.

    Every field is required at construction: missing fields raise TypeError and
    unknown keyword fields are rejected by the dataclass constructor.  Use
    `WriteRequest.idle()` for an explicit idle cycle and `from_mapping` when
    validating an external field mapping.
    """

    valid: int
    wvec: int
    mask: int
    data: int
    vword_offset: int
    wline: int

    def __post_init__(self) -> None:
        object.__setattr__(self, "valid", _require_int("valid", self.valid, 0, 1))
        object.__setattr__(self, "wvec", _require_int("wvec", self.wvec, 0, FULL_MASK))
        object.__setattr__(self, "mask", _require_int("mask", self.mask, 0, FULL_MASK))
        object.__setattr__(self, "data", _require_int("data", self.data, 0, DATA_MASK))
        object.__setattr__(
            self, "vword_offset", _require_int("vword_offset", self.vword_offset, 0, OFFSET_MASK)
        )
        object.__setattr__(self, "wline", _require_int("wline", self.wline, 0, 1))

    @classmethod
    def idle(cls) -> "WriteRequest":
        """Explicit all-zero idle write channel cycle."""
        return cls(valid=0, wvec=0, mask=0, data=0, vword_offset=0, wline=0)

    @classmethod
    def from_mapping(cls, fields: Mapping[str, Any]) -> "WriteRequest":
        """Construct from a mapping, rejecting unknown or missing fields."""
        return cls(**_strict_fields("WriteRequest", fields, WRITE_FIELDS))


@dataclass(frozen=True)
class FlushRequest:
    """One cycle of the maskFlushReq channel."""

    valid: int
    wvec: int

    def __post_init__(self) -> None:
        object.__setattr__(self, "valid", _require_int("valid", self.valid, 0, 1))
        object.__setattr__(self, "wvec", _require_int("wvec", self.wvec, 0, FULL_MASK))

    @classmethod
    def idle(cls) -> "FlushRequest":
        """Explicit all-zero idle flush channel cycle."""
        return cls(valid=0, wvec=0)

    @classmethod
    def from_mapping(cls, fields: Mapping[str, Any]) -> "FlushRequest":
        """Construct from a mapping, rejecting unknown or missing fields."""
        return cls(**_strict_fields("FlushRequest", fields, FLUSH_FIELDS))


@dataclass(frozen=True)
class CycleRequest:
    """All functional request channels driven at one rising clock edge."""

    write0: WriteRequest = field(default_factory=WriteRequest.idle)
    write1: WriteRequest = field(default_factory=WriteRequest.idle)
    flush: FlushRequest = field(default_factory=FlushRequest.idle)

    def __post_init__(self) -> None:
        if not isinstance(self.write0, WriteRequest):
            raise TypeError("write0 must be a WriteRequest")
        if not isinstance(self.write1, WriteRequest):
            raise TypeError("write1 must be a WriteRequest")
        if not isinstance(self.flush, FlushRequest):
            raise TypeError("flush must be a FlushRequest")

    @classmethod
    def idle(cls) -> "CycleRequest":
        return cls()

    @classmethod
    def from_mapping(cls, fields: Mapping[str, Any]) -> "CycleRequest":
        """Construct a cycle from channel mappings, rejecting unknown keys."""
        if not isinstance(fields, Mapping):
            raise TypeError(f"CycleRequest fields must be a mapping, got {type(fields).__name__}")
        unknown = sorted(set(fields) - set(CYCLE_FIELDS))
        if unknown:
            raise ValueError(f"CycleRequest has unknown field(s): {unknown}")

        def convert(value: Any, record_type: Any, name: str) -> Any:
            if value is None:
                return record_type.idle()
            if isinstance(value, record_type):
                return value
            if isinstance(value, Mapping):
                return record_type.from_mapping(value)
            raise TypeError(
                f"CycleRequest.{name} must be {record_type.__name__} or mapping, "
                f"got {type(value).__name__}"
            )

        return cls(
            write0=convert(fields.get("write0"), WriteRequest, "write0"),
            write1=convert(fields.get("write1"), WriteRequest, "write1"),
            flush=convert(fields.get("flush"), FlushRequest, "flush"),
        )


def sampled_widths_from_snapshot(snapshot: Any) -> dict[str, int]:
    """Record the actual readable width of every output leaf in this sample."""
    widths: dict[str, int] = {}
    data = snapshot["data"]
    mask = snapshot["mask"]
    for line in range(ROWS):
        for lane in range(LANES):
            for byte in range(BYTES):
                widths[f"io_dataOut_{line}_{lane}_{byte}"] = int(
                    data[f"d_{line}_{lane}_{byte}"].width
                )
                widths[f"io_maskOut_{line}_{lane}_{byte}"] = int(
                    mask[f"m_{line}_{lane}_{byte}"].width
                )
    return widths


@dataclass(frozen=True)
class RequestTicket:
    """Result of issuing one cycle request (before waiting for its response)."""

    uid: int
    request: CycleRequest
    issued_cycle: int
    channels: tuple[str, ...]
    accepted: bool
    accepted_cycle: int | None
    issue_result: Any = field(default=None, repr=False, compare=False)

    @property
    def commit_cycle(self) -> int | None:
        """Contract commit edge for an accepted request (fixed two-edge latency)."""
        return self.issued_cycle + 1 if self.accepted else None


@dataclass(frozen=True)
class Acceptance:
    """Valid-only acceptance decision for a ticket."""

    uid: int
    accepted: bool
    cycle: int | None
    channels: tuple[str, ...]
    reason: str = ""


@dataclass(frozen=True)
class Response:
    """Observed post-commit response with this sample's widths and spec expected.

    `sampled_widths` records the actual readable width of every sampled output
    port.  `expected` is the independent model snapshot at specification
    precision (full data bytes and mask bits), and `spec_widths` is the
    specification width map used to detect any sampling gap.
    """

    uid: int
    cycle: int
    snapshot: Any
    sampled_widths: Mapping[str, int]
    expected: Any
    spec_widths: Mapping[str, int]
    comparison: Any = None
    width_gaps: tuple[tuple[str, int, int], ...] = ()
    outstanding: int = 0

    @property
    def min_data_width(self) -> int:
        widths = [
            width
            for name, width in self.sampled_widths.items()
            if name.startswith("io_dataOut_")
        ]
        return min(widths) if widths else 0

    @property
    def min_mask_width(self) -> int:
        widths = [
            width
            for name, width in self.sampled_widths.items()
            if name.startswith("io_maskOut_")
        ]
        return min(widths) if widths else 0

    @property
    def has_width_gaps(self) -> bool:
        return bool(self.width_gaps)


@dataclass(frozen=True)
class Completion:
    """Result of the finish/completion check."""

    completed: bool
    outstanding: int
    observed_cycles: int
    cycle: int


class TransactionAPI:
    """Stable public transaction API implemented by the SbufferData env.

    Subclasses provide only the low-level clocked hooks `_api_advance`,
    `_api_pending_count`, `_api_cycle_index` and `_api_spec_widths`; all
    request validation, ticket tracking, sampled-width recording and completion
    checks live here.
    """

    def __init__(self) -> None:
        self._api_next_uid = 0
        self._api_open: dict[int, RequestTicket] = {}
        self._api_completed: dict[int, Response] = {}

    # -- hooks supplied by the concrete environment -------------------------
    async def _api_advance(self, request: CycleRequest, *, check_id: str | None = None) -> Any:
        raise TypeError("TransactionAPI must be used with an environment that advances cycles")

    def _api_pending_count(self) -> int:
        raise TypeError("TransactionAPI must be used with an environment with a pending model")

    def _api_cycle_index(self) -> int:
        raise TypeError("TransactionAPI must be used with an environment with a cycle counter")

    def _api_spec_widths(self) -> Mapping[str, int]:
        raise TypeError("TransactionAPI must be used with an environment with spec widths")

    # -- internal helpers ---------------------------------------------------
    def _api_reset(self) -> None:
        """Clear outstanding tickets after reset cancels in-flight work."""
        self._api_open.clear()
        self._api_completed.clear()

    @staticmethod
    def _active_channels(request: CycleRequest) -> tuple[str, ...]:
        channels: list[str] = []
        if request.write0.valid:
            channels.append("write0")
        if request.write1.valid:
            channels.append("write1")
        if request.flush.valid:
            channels.append("flush")
        return tuple(channels)

    def _build_response(self, ticket: RequestTicket, result: Any) -> Response:
        snapshot = result.snapshot
        sampled = sampled_widths_from_snapshot(snapshot)
        comparison = getattr(result, "comparison", None)
        gaps = tuple(getattr(comparison, "width_gaps", ())) if comparison is not None else ()
        cycle = int(getattr(result, "cycle", self._api_cycle_index()))
        return Response(
            uid=ticket.uid,
            cycle=cycle,
            snapshot=snapshot,
            sampled_widths=sampled,
            expected=getattr(result, "expected", None),
            spec_widths=self._api_spec_widths(),
            comparison=comparison,
            width_gaps=gaps,
            outstanding=self._api_pending_count(),
        )

    def _settle(self, cycle: int, result: Any) -> None:
        for uid, ticket in list(self._api_open.items()):
            if ticket.commit_cycle == cycle:
                self._api_completed[uid] = self._build_response(ticket, result)
                del self._api_open[uid]

    async def _api_advance_and_settle(
        self, request: CycleRequest, *, check_id: str | None = None
    ) -> Any:
        result = await self._api_advance(request, check_id=check_id)
        self._settle(self._api_cycle_index(), result)
        return result

    # -- public transaction API --------------------------------------------
    async def send(self, request: CycleRequest, *, check_id: str | None = None) -> RequestTicket:
        """Issue one cycle request and return its ticket.

        For this Valid-only interface a request is accepted at the capture edge
        exactly when at least one channel drives valid=1; no ready handshake is
        waited on.  Issuing does not mean the response has been returned.
        """
        if not isinstance(request, CycleRequest):
            raise TypeError(f"send expects CycleRequest, got {type(request).__name__}")
        result = await self._api_advance_and_settle(request, check_id=check_id)
        channels = self._active_channels(request)
        accepted = bool(channels)
        cycle = self._api_cycle_index()
        uid = self._api_next_uid
        self._api_next_uid += 1
        ticket = RequestTicket(
            uid=uid,
            request=request,
            issued_cycle=cycle,
            channels=channels,
            accepted=accepted,
            accepted_cycle=cycle if accepted else None,
            issue_result=result,
        )
        if accepted:
            self._api_open[uid] = ticket
        return ticket

    async def send_write(
        self,
        *,
        port: int = 0,
        fields: Mapping[str, Any] | None = None,
        check_id: str | None = None,
        **field_values: Any,
    ) -> RequestTicket:
        """Issue a write request on port 0 or 1 with strict field validation."""
        if port not in (0, 1):
            raise ValueError(f"port must be 0 or 1, got {port!r}")
        payload = _collect_fields("send_write", fields, field_values)
        write = WriteRequest.from_mapping(payload)
        request = CycleRequest(write0=write) if port == 0 else CycleRequest(write1=write)
        return await self.send(request, check_id=check_id)

    async def send_flush(
        self,
        *,
        fields: Mapping[str, Any] | None = None,
        check_id: str | None = None,
        **field_values: Any,
    ) -> RequestTicket:
        """Issue a mask flush request with strict field validation."""
        payload = _collect_fields("send_flush", fields, field_values)
        flush = FlushRequest.from_mapping(payload)
        return await self.send(CycleRequest(flush=flush), check_id=check_id)

    async def send_cycle(
        self,
        *,
        write0: WriteRequest | Mapping[str, Any] | None = None,
        write1: WriteRequest | Mapping[str, Any] | None = None,
        flush: FlushRequest | Mapping[str, Any] | None = None,
        check_id: str | None = None,
    ) -> RequestTicket:
        """Issue a combined cycle request; omitted channels are explicit idle."""
        request = CycleRequest.from_mapping(
            {"write0": write0, "write1": write1, "flush": flush}
        )
        return await self.send(request, check_id=check_id)

    async def wait_accepted(
        self, ticket: RequestTicket, *, timeout_cycles: int = 1
    ) -> Acceptance:
        """Report acceptance for a ticket issued on the Valid-only interface."""
        if not isinstance(ticket, RequestTicket):
            raise TypeError(f"wait_accepted expects RequestTicket, got {type(ticket).__name__}")
        if timeout_cycles < 0:
            raise ValueError("timeout_cycles must be >= 0")
        if ticket.accepted:
            return Acceptance(
                uid=ticket.uid,
                accepted=True,
                cycle=ticket.accepted_cycle,
                channels=ticket.channels,
                reason="valid=1 sampled at capture edge; Valid-only has no ready",
            )
        return Acceptance(
            uid=ticket.uid,
            accepted=False,
            cycle=None,
            channels=(),
            reason="all channel valid bits were 0; request was not accepted",
        )

    async def wait_response(
        self, ticket: RequestTicket, *, timeout_cycles: int = 1
    ) -> Response:
        """Return the commit-edge response for a ticket.

        The contract latency is fixed: a request captured at edge T commits at
        edge T+1.  This method advances exactly to that commit edge (it never
        polls output values) and returns the recorded response snapshot.
        """
        if not isinstance(ticket, RequestTicket):
            raise TypeError(f"wait_response expects RequestTicket, got {type(ticket).__name__}")
        if timeout_cycles < 1:
            raise ValueError("timeout_cycles must be >= 1")
        if not ticket.accepted:
            if ticket.issue_result is None:
                raise RuntimeError(f"ticket {ticket.uid} has no issue result")
            return self._build_response(ticket, ticket.issue_result)

        if ticket.uid in self._api_completed:
            return self._api_completed.pop(ticket.uid)

        commit_cycle = ticket.commit_cycle
        if ticket.uid not in self._api_open:
            raise RuntimeError(f"ticket {ticket.uid} is not outstanding")
        if commit_cycle is None:
            raise RuntimeError(f"ticket {ticket.uid} has no commit edge")

        current = self._api_cycle_index()
        if current > commit_cycle:
            self._api_open.pop(ticket.uid, None)
            raise TimeoutError(
                f"ticket {ticket.uid} commit edge {commit_cycle} already passed "
                f"at cycle {current}"
            )
        if commit_cycle - current > timeout_cycles:
            raise TimeoutError(
                f"ticket {ticket.uid} commit edge {commit_cycle} exceeds timeout "
                f"from cycle {current} with timeout_cycles={timeout_cycles}"
            )
        while self._api_cycle_index() < commit_cycle:
            await self._api_advance_and_settle(CycleRequest.idle())

        if ticket.uid in self._api_completed:
            return self._api_completed.pop(ticket.uid)
        self._api_open.pop(ticket.uid, None)
        raise TimeoutError(
            f"ticket {ticket.uid} had no response at commit edge {commit_cycle}"
        )

    async def finish(
        self,
        *,
        timeout_cycles: int | None = None,
        observe_cycles: int = 0,
        check_id: str | None = None,
    ) -> Completion:
        """Verify no captured obligation or unreturned response remains."""
        if timeout_cycles is not None and timeout_cycles < 0:
            raise ValueError("timeout_cycles must be >= 0")
        if observe_cycles < 0:
            raise ValueError("observe_cycles must be >= 0")

        def outstanding() -> int:
            return self._api_pending_count() + len(self._api_open) + len(self._api_completed)

        if outstanding() != 0:
            raise ScoreboardIncompleteError(
                f"{self._api_pending_count()} captured request(s) pending commit, "
                f"{len(self._api_open)} accepted ticket(s) without response, "
                f"{len(self._api_completed)} unreturned response(s); "
                "advance/collect the response before finish()"
            )
        observed = 0
        for _ in range(observe_cycles):
            await self._api_advance_and_settle(CycleRequest.idle(), check_id=check_id)
            observed += 1
            if outstanding() != 0:
                raise ScoreboardIncompleteError(
                    f"obligation appeared during finish() observe cycle {observed}"
                )
        return Completion(
            completed=True,
            outstanding=0,
            observed_cycles=observed,
            cycle=self._api_cycle_index(),
        )


__all__ = [
    "ROWS",
    "LANES",
    "BYTES",
    "FULL_MASK",
    "DATA_MASK",
    "OFFSET_MASK",
    "WRITE_FIELDS",
    "FLUSH_FIELDS",
    "CYCLE_FIELDS",
    "CHANNEL_NAMES",
    "WriteRequest",
    "FlushRequest",
    "CycleRequest",
    "sampled_widths_from_snapshot",
    "RequestTicket",
    "Acceptance",
    "Response",
    "Completion",
    "TransactionAPI",
]
