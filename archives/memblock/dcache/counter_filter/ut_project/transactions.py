"""Immutable transaction types for the CounterFilter UT environment.

These types describe legal public-port transactions only:

* `CacheLine` is the full 10-bit identity `(idx[7:0], way[1:0])`.
* `EnqBatch` is one rising-edge offer on the three `io_ld_in` ports.  A port
  may be `None` (explicit idle: `valid=0`, payload 0), a `CacheLine` (valid
  offer), or an `EnqPortOffer` carrying `valid` plus an arbitrary in-width
  `(idx, way)` payload.  The last form is how a legal invalid-port payload
  (`valid=0` with non-zero idx/way, required by SC-ENQ-INVALID-PORT) is driven
  without hiding the payload fields.
* `QueryBatch` is one combinational-cycle request on the three `io_query`
  ports.  A port may be invalid with an arbitrary in-width `(idx, way)` payload
  so `req_valid=0` gating can be checked without hiding the payload fields.
* `CycleObservation` is the immutable same-cycle snapshot captured after
  combinational settling and before the next rising edge.  It contains every
  public input and output field decoded to plain integers.

Invalid encodings (unknown port, wrong width, duplicate port, wrong field
count, non-integer) raise `ValueError` or `TypeError` at construction.  Inputs
are never coerced with `int(...)`: booleans, floats and strings are rejected.
Unknown mapping keys and missing required fields raise; no field is defaulted
from an actual DUT value.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Iterable, Mapping

IDX_WIDTH = 8
WAY_WIDTH = 2
IDX_MAX = (1 << IDX_WIDTH) - 1
WAY_MAX = (1 << WAY_WIDTH) - 1
NUM_LD_PORTS = 3
NUM_QUERY_PORTS = 3
PHYSICAL_SLOTS = 15
MAX_LEGAL_OCCUPANCY = 12
LIFETIME_CYCLES = 4


def _check_int(name: str, value: Any, low: int, high: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{name} must be an integer, got {value!r}")
    if value < low or value > high:
        raise ValueError(f"{name} out of range [{low}, {high}]: {value}")
    return value


@dataclass(frozen=True, slots=True)
class CacheLine:
    """Full 10-bit entry identity (idx[7:0], way[1:0])."""

    idx: int
    way: int

    def __post_init__(self) -> None:
        _check_int("idx", self.idx, 0, IDX_MAX)
        _check_int("way", self.way, 0, WAY_MAX)

    @property
    def identity(self) -> tuple[int, int]:
        return (self.idx, self.way)


@dataclass(frozen=True, slots=True)
class EnqPortOffer:
    """One `io_ld_in` port offer; payload is legal in-width even when invalid."""

    valid: int
    idx: int
    way: int

    def __post_init__(self) -> None:
        _check_int("ld_in valid", self.valid, 0, 1)
        _check_int("ld_in idx", self.idx, 0, IDX_MAX)
        _check_int("ld_in way", self.way, 0, WAY_MAX)

    @property
    def line(self) -> tuple[int, int]:
        return (self.idx, self.way)

    @property
    def identity(self) -> tuple[int, int]:
        return (self.idx, self.way)


def _coerce_line(value: Any) -> CacheLine:
    if isinstance(value, CacheLine):
        return value
    if isinstance(value, (tuple, list)):
        if len(value) != 2:
            raise ValueError(
                f"line tuple must have exactly 2 fields (idx, way), got {value!r}"
            )
        return CacheLine(value[0], value[1])
    raise TypeError(f"expected CacheLine or (idx, way), got {value!r}")


def _coerce_enq_port(value: Any) -> CacheLine | EnqPortOffer | None:
    if value is None or isinstance(value, (CacheLine, EnqPortOffer)):
        return value
    return _coerce_line(value)


@dataclass(frozen=True, slots=True)
class EnqBatch:
    """One-cycle offer on all three `io_ld_in` ports."""

    ports: tuple[CacheLine | EnqPortOffer | None, ...] = (None, None, None)

    def __post_init__(self) -> None:
        ports = tuple(self.ports)
        if len(ports) != NUM_LD_PORTS:
            raise ValueError(f"EnqBatch needs exactly {NUM_LD_PORTS} ports, got {len(ports)}")
        for port, line in enumerate(ports):
            if line is not None and not isinstance(line, (CacheLine, EnqPortOffer)):
                raise TypeError(
                    f"port {port} must be CacheLine, EnqPortOffer or None, got {line!r}"
                )
        object.__setattr__(self, "ports", ports)

    @classmethod
    def idle(cls) -> "EnqBatch":
        return cls((None, None, None))

    @classmethod
    def from_ports(
        cls,
        ports: Mapping[int, CacheLine | EnqPortOffer | tuple[int, int] | None],
    ) -> "EnqBatch":
        entries: list[CacheLine | EnqPortOffer | None] = [None, None, None]
        for port, value in ports.items():
            _check_int("ld_in port", port, 0, NUM_LD_PORTS - 1)
            entries[port] = _coerce_enq_port(value)
        return cls(tuple(entries))

    @classmethod
    def single(cls, idx: int, way: int, port: int = 0) -> "EnqBatch":
        return cls.from_ports({port: CacheLine(idx, way)})

    @property
    def offers(self) -> tuple[EnqPortOffer, ...]:
        """Normalized per-port (valid, idx, way) offers for all three ports."""

        normalized: list[EnqPortOffer] = []
        for entry in self.ports:
            if entry is None:
                normalized.append(EnqPortOffer(0, 0, 0))
            elif isinstance(entry, CacheLine):
                normalized.append(EnqPortOffer(1, entry.idx, entry.way))
            else:
                normalized.append(entry)
        return tuple(normalized)

    @property
    def valid_ports(self) -> tuple[int, ...]:
        return tuple(
            port for port, offer in enumerate(self.offers) if offer.valid == 1
        )

    @property
    def payloads(self) -> dict[int, tuple[int, int]]:
        return {
            port: offer.line
            for port, offer in enumerate(self.offers)
            if offer.valid == 1
        }

    @property
    def lines(self) -> tuple[CacheLine, ...]:
        return tuple(
            CacheLine(offer.idx, offer.way)
            for offer in self.offers
            if offer.valid == 1
        )

    @property
    def identities(self) -> tuple[tuple[int, int], ...]:
        return tuple(offer.line for offer in self.offers if offer.valid == 1)

    @property
    def count(self) -> int:
        return len(self.valid_ports)

    def drive_values(self) -> dict[str, int]:
        values: dict[str, int] = {}
        for port, offer in enumerate(self.offers):
            values[f"io_ld_in_{port}_valid"] = offer.valid
            values[f"io_ld_in_{port}_bits_idx"] = offer.idx
            values[f"io_ld_in_{port}_bits_way"] = offer.way
        return values


@dataclass(frozen=True, slots=True)
class QueryPortRequest:
    """One query port request; payload is always a legal in-width encoding."""

    valid: int
    idx: int
    way: int

    def __post_init__(self) -> None:
        _check_int("req_valid", self.valid, 0, 1)
        _check_int("req_idx", self.idx, 0, IDX_MAX)
        _check_int("req_way", self.way, 0, WAY_MAX)

    @property
    def line(self) -> tuple[int, int]:
        return (self.idx, self.way)


def _idle_query_request() -> QueryPortRequest:
    return QueryPortRequest(0, 0, 0)


@dataclass(frozen=True, slots=True)
class QueryBatch:
    """One-cycle request on all three combinational query ports."""

    ports: tuple[QueryPortRequest, QueryPortRequest, QueryPortRequest] = (
        QueryPortRequest(0, 0, 0),
        QueryPortRequest(0, 0, 0),
        QueryPortRequest(0, 0, 0),
    )

    def __post_init__(self) -> None:
        ports = tuple(self.ports)
        if len(ports) != NUM_QUERY_PORTS:
            raise ValueError(
                f"QueryBatch needs exactly {NUM_QUERY_PORTS} ports, got {len(ports)}"
            )
        for port, request in enumerate(ports):
            if not isinstance(request, QueryPortRequest):
                raise TypeError(
                    f"port {port} must be QueryPortRequest, got {request!r}"
                )
        object.__setattr__(self, "ports", ports)

    @classmethod
    def idle(cls) -> "QueryBatch":
        return cls(tuple(_idle_query_request() for _ in range(NUM_QUERY_PORTS)))

    @classmethod
    def from_ports(
        cls, ports: Mapping[int, QueryPortRequest | tuple[int, int] | None]
    ) -> "QueryBatch":
        entries: list[QueryPortRequest] = [_idle_query_request() for _ in range(NUM_QUERY_PORTS)]
        for port, value in ports.items():
            _check_int("query port", port, 0, NUM_QUERY_PORTS - 1)
            if value is None:
                entries[port] = _idle_query_request()
            elif isinstance(value, QueryPortRequest):
                entries[port] = value
            elif isinstance(value, (tuple, list)):
                if len(value) != 2:
                    raise ValueError(
                        "query tuple must have exactly 2 fields (idx, way), "
                        f"got {value!r}"
                    )
                idx, way = value
                entries[port] = QueryPortRequest(1, idx, way)
            else:
                raise TypeError(
                    f"port {port} must be QueryPortRequest, (idx, way) or None, "
                    f"got {value!r}"
                )
        return cls(tuple(entries))

    @classmethod
    def single(cls, idx: int, way: int, port: int = 0) -> "QueryBatch":
        return cls.from_ports({port: (idx, way)})

    @property
    def valid_ports(self) -> tuple[int, ...]:
        return tuple(port for port, req in enumerate(self.ports) if req.valid == 1)

    @property
    def requests(self) -> tuple[QueryPortRequest, QueryPortRequest, QueryPortRequest]:
        return self.ports

    def drive_values(self) -> dict[str, int]:
        values: dict[str, int] = {}
        for port in range(NUM_QUERY_PORTS):
            req = self.ports[port]
            values[f"io_query_{port}_req_valid"] = req.valid
            values[f"io_query_{port}_req_bits_idx"] = req.idx
            values[f"io_query_{port}_req_bits_way"] = req.way
        return values


@dataclass(frozen=True, slots=True)
class CycleObservation:
    """Immutable public-port snapshot at one combinational evaluation point."""

    cycle_index: int
    edge_index: int
    reset: int
    clock: int
    enq: EnqBatch
    query: QueryBatch
    responses: tuple[int, int, int]
    raw_values: tuple[tuple[str, int], ...] = ()

    def raw(self) -> dict[str, int]:
        return dict(self.raw_values)

    def value(self, name: str) -> int:
        for key, value in self.raw_values:
            if key == name:
                return value
        raise KeyError(name)


@dataclass(frozen=True, slots=True)
class QueryPortObservation:
    """One query port request/response pair compared against the model."""

    cycle_index: int
    edge_index: int
    port: int
    req_valid: int
    req_idx: int
    req_way: int
    resp: int


def decode_snapshot_values(sample: Any, port_names: Iterable[str]) -> dict[str, int]:
    """Decode an immutable BundleValue snapshot into plain integer port values."""

    values: dict[str, int] = {}
    for name in port_names:
        try:
            logic = sample[name]
        except KeyError as error:
            raise ValueError(f"snapshot is missing port {name!r}") from error
        if not getattr(logic, "is_known", True):
            raise ValueError(f"snapshot port {name!r} contains X/Z bits: {logic!r}")
        values[name] = int(logic.as_int())
    return values


def decode_enq_batch(values: Mapping[str, int]) -> EnqBatch:
    """Decode all three ld_in ports, preserving invalid-port payload fields."""

    offers: list[EnqPortOffer] = []
    for port in range(NUM_LD_PORTS):
        valid = values[f"io_ld_in_{port}_valid"]
        if valid not in (0, 1):
            raise ValueError(f"io_ld_in_{port}_valid is not 0/1: {valid!r}")
        offers.append(
            EnqPortOffer(
                valid,
                values[f"io_ld_in_{port}_bits_idx"],
                values[f"io_ld_in_{port}_bits_way"],
            )
        )
    return EnqBatch(tuple(offers))


def decode_query_batch(values: Mapping[str, int]) -> QueryBatch:
    ports: list[QueryPortRequest] = []
    for port in range(NUM_QUERY_PORTS):
        valid = values[f"io_query_{port}_req_valid"]
        if valid not in (0, 1):
            raise ValueError(f"io_query_{port}_req_valid is not 0/1: {valid!r}")
        ports.append(
            QueryPortRequest(
                valid,
                values[f"io_query_{port}_req_bits_idx"],
                values[f"io_query_{port}_req_bits_way"],
            )
        )
    return QueryBatch(tuple(ports))


def decode_responses(values: Mapping[str, int]) -> tuple[int, int, int]:
    responses = tuple(values[f"io_query_{port}_resp"] for port in range(NUM_QUERY_PORTS))
    for port, resp in enumerate(responses):
        if resp not in (0, 1):
            raise ValueError(f"io_query_{port}_resp is not 0/1: {resp!r}")
    return responses
