"""Stable basic transaction API for SyncDataModuleTemplate_BackendPC_64entry.

The environment used to expose only whole-edge snapshots, which made it easy to
mistake "an edge happened" for "the request was accepted" or "the obligation was
settled".  This module makes the transaction states explicit:

* prepared  -- build_read_request / build_write_request validated the field set
               and legal domain; nothing is on the wire yet;
* emitted   -- emit / emit_read / emit_write registered a validated request for
               the next rising edge (no clock advance);
* accepted  -- accept_emitted advanced one rising edge and latched the request;
               it returns ReadAccept / WriteAccept;
* response  -- observe_accept advanced one held edge and captured the read data
               for exactly the accepted requests (ReadResponse);
* completed -- WriteComplete (the commit edge) and DUTEnv.finish (no outstanding
               accepted read/write, no checker mismatch).

A raw TickSnapshot is only the response-edge sample; it is not an accept or a
completion token.  The legal domains and the "unknown/missing field or out of
range raises instead of zero-filling or truncating" rule live here so the
environment and the tests share one authority.  Nothing in this module reads a
DUT internal register to build an expected value, and no test drives a pin.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Mapping, Optional, Tuple

from .bundle import ADDR_WIDTH, DATA_WIDTH, READ_PORT_COUNT

ADDRESS_SPACE = 1 << ADDR_WIDTH
DATA_LIMIT = 1 << DATA_WIDTH


# -- errors -----------------------------------------------------------------


class TransactionError(ValueError):
    """A transaction API call violated the legal request contract."""


class FieldError(TransactionError):
    """A request field set was incomplete or carried unknown keys."""


class UnknownFieldError(FieldError):
    """A request carried a field this DUT transaction does not define."""


class MissingFieldError(FieldError):
    """A required request field was absent."""


class InvalidReadPortError(TransactionError):
    """A read-port index is outside 0..16."""


class InvalidAddressError(TransactionError):
    """A write/read address is outside the 6-bit 0..63 space."""


class InvalidDataError(TransactionError):
    """A write payload is outside the 50-bit 0..2**50-1 space."""


# -- field validation ------------------------------------------------------


def _as_int(value: object, error: type, label: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise error(f"{label} must be an int, got {type(value).__name__}: {value!r}")
    return value


def validate_read_port(port: object) -> int:
    """Return port if it is a legal read-port index, else raise."""

    port = _as_int(port, InvalidReadPortError, "read port")
    if not 0 <= port < READ_PORT_COUNT:
        raise InvalidReadPortError(
            f"read port {port} outside legal range 0..{READ_PORT_COUNT - 1}"
        )
    return port


def validate_address(address: object) -> int:
    """Return address if it is a legal 6-bit address, else raise."""

    address = _as_int(address, InvalidAddressError, "address")
    if not 0 <= address < ADDRESS_SPACE:
        raise InvalidAddressError(
            f"address {address} outside legal range 0..{ADDRESS_SPACE - 1}"
        )
    return address


def validate_data(data: object) -> int:
    """Return data if it fits the full 50-bit payload, else raise."""

    data = _as_int(data, InvalidDataError, "data")
    if not 0 <= data < DATA_LIMIT:
        raise InvalidDataError(
            f"data {data:#x} outside legal 50-bit range 0..{DATA_LIMIT - 1:#x}"
        )
    return data


def _require_fields(fields, required, kind: str) -> None:
    if not isinstance(fields, Mapping):
        raise TransactionError(
            f"{kind} fields must be a mapping, got {type(fields).__name__}"
        )
    present = set(fields)
    unknown = present - required
    missing = required - present
    if unknown:
        raise UnknownFieldError(
            f"unknown {kind} field(s) {sorted(unknown)}; allowed {sorted(required)}"
        )
    if missing:
        raise MissingFieldError(
            f"missing {kind} field(s) {sorted(missing)}; required {sorted(required)}"
        )


# -- request objects (prepared / emitted) ----------------------------------


@dataclass(frozen=True)
class ReadRequest:
    """A validated read request; emit_cycle is set only once emitted."""

    port: int
    address: int
    emit_cycle: Optional[int] = None

    @property
    def emitted(self) -> bool:
        return self.emit_cycle is not None


@dataclass(frozen=True)
class WriteRequest:
    """A validated write request; emit_cycle is set only once emitted."""

    address: int
    data: int
    emit_cycle: Optional[int] = None

    @property
    def emitted(self) -> bool:
        return self.emit_cycle is not None


@dataclass(frozen=True)
class ReadAccept:
    """A read latched by a rising edge (accepted, not yet responded)."""

    request: ReadRequest
    accept_cycle: int

    @property
    def port(self) -> int:
        return self.request.port

    @property
    def address(self) -> int:
        return self.request.address


@dataclass(frozen=True)
class WriteAccept:
    """A write latched by a rising edge (accepted, not yet committed)."""

    request: WriteRequest
    accept_cycle: int

    @property
    def address(self) -> int:
        return self.request.address

    @property
    def data(self) -> int:
        return self.request.data


# -- response / completion objects -----------------------------------------


@dataclass(frozen=True)
class ReadResponse:
    """Read data sampled on the held edge after acceptance."""

    accept: ReadAccept
    response_cycle: int
    data: int
    expected: Optional[int]
    compared: bool
    bypass: bool

    @property
    def port(self) -> int:
        return self.accept.port

    @property
    def address(self) -> int:
        return self.accept.address

    @property
    def settled(self) -> bool:
        """True only when the response was actually compared to an expected."""

        return (
            self.compared
            and self.expected is not None
            and self.data == self.expected
        )


@dataclass(frozen=True)
class WriteComplete:
    """A write committed on the edge after acceptance."""

    accept: WriteAccept
    commit_cycle: int

    @property
    def address(self) -> int:
        return self.accept.address

    @property
    def data(self) -> int:
        return self.accept.data


@dataclass(frozen=True)
class AcceptBatch:
    """All requests accepted on one rising edge."""

    edge_cycle: int
    reads: Tuple[ReadAccept, ...]
    write: Optional[WriteAccept]


@dataclass(frozen=True)
class ObserveBatch:
    """Responses and write commit observed on the held edge after a batch."""

    edge_cycle: int
    responses: Tuple[ReadResponse, ...]
    write: Optional[WriteComplete]


@dataclass(frozen=True)
class ReadTransaction:
    """A read with its explicit prepared/emitted/accepted/responded states."""

    request: ReadRequest
    accept: Optional[ReadAccept] = None
    response: Optional[ReadResponse] = None

    @property
    def emitted(self) -> bool:
        return self.request.emitted

    @property
    def accepted(self) -> bool:
        return self.accept is not None

    @property
    def responded(self) -> bool:
        return self.response is not None

    @property
    def settled(self) -> bool:
        return self.response is not None and self.response.settled

    @property
    def data(self) -> Optional[int]:
        return None if self.response is None else self.response.data


@dataclass(frozen=True)
class WriteTransaction:
    """A write with its explicit prepared/emitted/accepted/committed states."""

    request: WriteRequest
    accept: Optional[WriteAccept] = None
    complete: Optional[WriteComplete] = None

    @property
    def emitted(self) -> bool:
        return self.request.emitted

    @property
    def accepted(self) -> bool:
        return self.accept is not None

    @property
    def committed(self) -> bool:
        return self.complete is not None

    @property
    def settled(self) -> bool:
        return self.complete is not None


# -- field-set constructors (prepared requests) ----------------------------


def build_read_request(fields) -> ReadRequest:
    """Validate a read field mapping and return a prepared request."""

    _require_fields(fields, {"port", "address"}, "read")
    return ReadRequest(
        port=validate_read_port(fields["port"]),
        address=validate_address(fields["address"]),
    )


def build_write_request(fields) -> WriteRequest:
    """Validate a write field mapping and return a prepared request.

    A write has no optional field: both address and data are required, so a
    partial write mapping is rejected rather than completed with a default zero.
    """

    _require_fields(fields, {"address", "data"}, "write")
    return WriteRequest(
        address=validate_address(fields["address"]),
        data=validate_data(fields["data"]),
    )


# -- mixin used by DUTEnv ---------------------------------------------------


class BasicTransactionAPI:
    """Emit / accept / observe / complete API mixed into DUTEnv.

    The mixin only assumes self._edge, self.cycle and the pending-write
    bookkeeping that DUTEnv already provides; it never drives pins directly.
    """

    def _init_transaction_api(self) -> None:
        self._pending_reads = []
        self._pending_write = None
        self._pending_accept = None

    # prepared requests
    def read_request(self, fields) -> ReadRequest:
        """Validate a read field mapping (raises on unknown/missing/out of range)."""

        return build_read_request(fields)

    def write_request(self, fields) -> WriteRequest:
        """Validate a write field mapping (raises on unknown/missing/out of range)."""

        return build_write_request(fields)

    # emit
    def emit(self, request):
        """Register a prepared request for the next edge; no clock advance."""

        if isinstance(request, ReadRequest):
            if request.emit_cycle is not None:
                raise TransactionError("read request was already emitted")
            emitted = replace(request, emit_cycle=self.cycle)
            for pending in self._pending_reads:
                if pending.port == emitted.port:
                    raise TransactionError(
                        f"read port {emitted.port} already has an emitted request "
                        "waiting for the next edge"
                    )
            self._pending_reads.append(emitted)
            return emitted
        if isinstance(request, WriteRequest):
            if request.emit_cycle is not None:
                raise TransactionError("write request was already emitted")
            if self._pending_write is not None:
                raise TransactionError(
                    "a write is already emitted for the next edge"
                )
            emitted = replace(request, emit_cycle=self.cycle)
            self._pending_write = emitted
            return emitted
        raise TransactionError(
            f"cannot emit object of type {type(request).__name__}"
        )

    def emit_read(self, port: object, address: object) -> ReadRequest:
        """Validate and emit one read request (emit state, not accepted)."""

        return self.emit(
            ReadRequest(
                port=validate_read_port(port),
                address=validate_address(address),
            )
        )

    def emit_write(self, address: object, data: object) -> WriteRequest:
        """Validate and emit one write request (emit state, not accepted)."""

        return self.emit(
            WriteRequest(
                address=validate_address(address),
                data=validate_data(data),
            )
        )

    # accept
    def accept_emitted(self) -> AcceptBatch:
        """Advance one rising edge and return the accepted requests."""

        if self._pending_accept is not None:
            raise TransactionError(
                "the previous accepted batch must be observed with "
                "observe_accept before another accept"
            )
        if not self._pending_reads and self._pending_write is None:
            raise TransactionError("accept_emitted called with no emitted request")

        ren = [0] * READ_PORT_COUNT
        raddr = [0] * READ_PORT_COUNT
        for request in self._pending_reads:
            ren[request.port] = 1
            raddr[request.port] = request.address

        wen = 0
        waddr = 0
        wdata = 0
        if self._pending_write is not None:
            wen = 1
            waddr = self._pending_write.address
            wdata = self._pending_write.data

        self._edge(ren=ren, raddr=raddr, wen=wen, waddr=waddr, wdata=wdata)
        accept_cycle = self.cycle

        reads = tuple(
            ReadAccept(request=request, accept_cycle=accept_cycle)
            for request in self._pending_reads
        )
        write = (
            WriteAccept(request=self._pending_write, accept_cycle=accept_cycle)
            if self._pending_write is not None
            else None
        )
        batch = AcceptBatch(edge_cycle=accept_cycle, reads=reads, write=write)
        self._pending_reads = []
        self._pending_write = None
        self._pending_accept = batch
        return batch

    # response / completion
    def observe_accept(self, batch: AcceptBatch) -> ObserveBatch:
        """Advance one held edge and capture responses for exactly this batch."""

        if self._pending_accept is not batch:
            raise TransactionError(
                "observe_accept requires the AcceptBatch returned by accept_emitted"
            )
        snapshot = self._edge()
        responses = []
        for accept in batch.reads:
            port = accept.port
            responses.append(
                ReadResponse(
                    accept=accept,
                    response_cycle=self.cycle,
                    data=snapshot.rdata[port],
                    expected=snapshot.expected[port],
                    compared=snapshot.compared[port],
                    bypass=snapshot.bypass[port],
                )
            )
        complete = None
        if batch.write is not None:
            if snapshot.committed is None:
                raise TransactionError(
                    f"write accepted at cycle {batch.write.accept_cycle} "
                    "did not commit on the following edge"
                )
            complete = WriteComplete(
                accept=batch.write,
                commit_cycle=snapshot.committed.commit_cycle,
            )
        self._pending_accept = None
        return ObserveBatch(
            edge_cycle=self.cycle,
            responses=tuple(responses),
            write=complete,
        )

    # one-call convenience
    def read_transaction(self, port: object, address: object) -> ReadTransaction:
        """Emit, accept and observe one read, returning its explicit states."""

        request = self.emit_read(port, address)
        batch = self.accept_emitted()
        observed = self.observe_accept(batch)
        return ReadTransaction(
            request=request,
            accept=batch.reads[0],
            response=observed.responses[0],
        )

    def write_transaction(self, address: object, data: object) -> WriteTransaction:
        """Emit, accept and commit one write, returning its explicit states."""

        request = self.emit_write(address, data)
        batch = self.accept_emitted()
        observed = self.observe_accept(batch)
        return WriteTransaction(
            request=request,
            accept=batch.write,
            complete=observed.write,
        )
