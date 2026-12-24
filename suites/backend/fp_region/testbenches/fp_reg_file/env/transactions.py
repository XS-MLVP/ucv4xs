"""Transaction types for the FpRegFile environment.

The DUT has no ready/valid handshake: a write is a single-cycle commit
(``wen=1`` at the rising edge) and a read address is latched unconditionally
every rising edge.  These types validate the legal input domain described in
``docs/spec/design/FpRegFile.md`` before any pin is driven.

The API separates four transaction phases:

* emit/produce: build and validate a request; no pin is driven yet.
* accept: the request is driven on one rising edge and consumed by the DUT.
* response: read data/debug sampled after that edge has combinational settled.
* finish/end: close the scenario with no outstanding emitted request.

There is no ready/valid backpressure, so an offered active write is accepted at
the next rising edge.  Missing, unknown or out-of-range fields raise instead of
being filled with zero.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Mapping, Optional, Tuple

DATA_MASK = (1 << 64) - 1
ADDRESS_LIMIT = 256
READ_PORT_COUNT = 14
WRITE_PORT_COUNT = 7


class TransactionContractError(ValueError):
    """A transaction field is missing, unknown or outside the legal domain."""


def check_port(value: int, count: int, *, where: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError("%s must be an int, got %r" % (where, type(value).__name__))
    if not 0 <= value < count:
        raise TransactionContractError(
            "%s=%d is outside 0..%d" % (where, value, count - 1)
        )
    return value


def check_address(value: int, *, where: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError("%s must be an int, got %r" % (where, type(value).__name__))
    if not 0 <= value < ADDRESS_LIMIT:
        raise TransactionContractError("%s=%d is outside 0..255" % (where, value))
    return value


def check_data(value: int, *, where: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError("%s must be an int, got %r" % (where, type(value).__name__))
    if not 0 <= value <= DATA_MASK:
        raise TransactionContractError(
            "%s does not fit in 64 bits: %r" % (where, value)
        )
    return value


@dataclass(frozen=True)
class WriteRequest:
    """One write-port value sampled at a rising edge; ``wen=False`` is idle."""

    port: int
    addr: int
    data: int
    wen: bool = True

    def __post_init__(self) -> None:
        check_port(self.port, WRITE_PORT_COUNT, where="write port")
        check_address(self.addr, where="write addr")
        check_data(self.data, where="write data")
        if not isinstance(self.wen, bool):
            raise TypeError("wen must be a bool")

    def drive_value(self) -> dict:
        return {"wen": 1 if self.wen else 0, "addr": self.addr, "data": self.data}


@dataclass(frozen=True)
class ReadRequest:
    """One read-port address latched at a rising edge; there is no read enable."""

    port: int
    addr: int

    def __post_init__(self) -> None:
        check_port(self.port, READ_PORT_COUNT, where="read port")
        check_address(self.addr, where="read addr")


@dataclass(frozen=True)
class ReadResponse:
    """Combinational read data captured after the latch/write edge settled."""

    port: int
    addr: int
    data: int

    def __post_init__(self) -> None:
        check_port(self.port, READ_PORT_COUNT, where="read response port")
        check_address(self.addr, where="read response addr")
        check_data(self.data, where="read response data")


_WRITE_FIELDS = frozenset(("port", "addr", "data", "wen"))
_READ_FIELDS = frozenset(("port", "addr"))


def _validate_field_set(fields, required, allowed, where: str) -> None:
    if not isinstance(fields, Mapping):
        raise TypeError("%s must be a mapping of fields" % where)
    unknown = set(fields) - allowed
    missing = required - set(fields)
    if unknown:
        raise TransactionContractError(
            "%s has unknown field(s): %s" % (where, ", ".join(sorted(unknown)))
        )
    if missing:
        raise TransactionContractError(
            "%s is missing field(s): %s" % (where, ", ".join(sorted(missing)))
        )


def coerce_write_request(fields, *, where: str = "write request") -> WriteRequest:
    """Build a write request from an exact field mapping.

    ``wen`` is required on purpose: a missing write-enable must not silently
    become a commit.
    """

    _validate_field_set(fields, _WRITE_FIELDS, _WRITE_FIELDS, where)
    return WriteRequest(
        port=fields["port"],
        addr=fields["addr"],
        data=fields["data"],
        wen=fields["wen"],
    )


def coerce_read_request(fields, *, where: str = "read request") -> ReadRequest:
    """Build a read request from an exact field mapping."""

    _validate_field_set(fields, _READ_FIELDS, _READ_FIELDS, where)
    return ReadRequest(port=fields["port"], addr=fields["addr"])


@dataclass(frozen=True)
class CycleObservation:
    """Immutable record of one sampled DUT cycle."""

    index: int
    read_addrs: Tuple[int, ...]
    writes: Tuple[WriteRequest, ...] = field(default_factory=tuple)
    pre_read_data: Tuple[int, ...] = field(default_factory=tuple)
    post_read_data: Tuple[int, ...] = field(default_factory=tuple)
    debug: Tuple[int, ...] = field(default_factory=tuple)
    checked: int = 0
    skipped_uninitialized: int = 0
    newly_initialized: Tuple[int, ...] = field(default_factory=tuple)
    read_requests: Tuple[ReadRequest, ...] = field(default_factory=tuple)
    pre_responses: Tuple[ReadResponse, ...] = field(default_factory=tuple)
    responses: Tuple[ReadResponse, ...] = field(default_factory=tuple)

    @property
    def active_writes(self) -> Tuple[WriteRequest, ...]:
        return tuple(item for item in self.writes if item.wen)

    def response(self, port: int) -> ReadResponse:
        check_port(port, READ_PORT_COUNT, where="read response port")
        for item in self.responses:
            if item.port == port:
                return item
        raise TransactionContractError(
            "cycle %d has no read response for port %d" % (self.index, port)
        )

    def pre_response(self, port: int) -> ReadResponse:
        check_port(port, READ_PORT_COUNT, where="read pre-response port")
        for item in self.pre_responses:
            if item.port == port:
                return item
        raise TransactionContractError(
            "cycle %d has no pre-edge read response for port %d"
            % (self.index, port)
        )


def normalize_read_addresses(values: Optional[object]) -> Tuple[int, ...]:
    """Return one validated read address per read port.

    A missing vector is an error; silently converting it to all zero would
    invent a transaction the caller never requested.
    """

    if values is None:
        raise TransactionContractError(
            "read addresses are required; refusing to zero-fill a missing vector"
        )
    if isinstance(values, bool):
        raise TypeError("read addresses must be an int or a sequence")
    if isinstance(values, int):
        values = [values] * READ_PORT_COUNT
    try:
        result = tuple(values)  # type: ignore[arg-type]
    except TypeError as error:
        raise TypeError("read addresses must be an int or a sequence") from error
    if len(result) != READ_PORT_COUNT:
        raise TransactionContractError(
            "read address vector needs %d entries, got %d"
            % (READ_PORT_COUNT, len(result))
        )
    for port, addr in enumerate(result):
        check_address(addr, where="read addr[%d]" % port)
    return result


def normalize_writes(writes) -> Tuple[WriteRequest, ...]:
    result = []
    for item in writes:
        if not isinstance(item, WriteRequest):
            raise TypeError("cycle writes must be WriteRequest instances")
        result.append(item)
    ports = [item.port for item in result]
    if len(ports) != len(set(ports)):
        raise TransactionContractError(
            "one WriteRequest per physical write port per cycle"
        )
    return tuple(result)
