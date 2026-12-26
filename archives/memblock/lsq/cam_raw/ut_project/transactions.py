"""Transaction types and lifecycle results for the LqPAddrModule_1 CAM environment.

Units and legal domain come from the candidate design contract
(ut_project/docs/spec/design/LqPAddrModule_1.md):
- 56 slots (0..55), 3 write ports, 24-bit comparison keys, 2 query ports;
- enabled write ports must carry addresses in 0..55 and distinct same-cycle
  addresses (same-cycle same-address multi-write is an open illegal domain);
- disabled write ports may carry arbitrary 6-bit poison addresses/data, which
  must never change storage;
- query inputs are 24-bit keys plus a 1-bit checkLine mode and are pure
  combinational (no valid/ready handshake).

Lifecycle vocabulary:
- Request issue: constructing a validated WriteBatch/QueryRequest payload for
  the environment; it never touches physical DUT pins.
- Write acceptance: WriteAcceptance pairs the issued request with the rising
  edge N monitor snapshot and requires the captured inputs to equal the
  request.  Acceptance does not mean visibility or a query response: with
  numWDelay=2 the new key is visible to combinational queries only after edge
  N+1.
- Query response: QueryResponse pairs a combinational query request with the
  stable 2 x 56-bit mask snapshot sampled at CombStable (no handshake).
- Completion: FinishResult reports the drained edge, zero outstanding accepted
  writes and confirmed idle write inputs after env.finish().
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

NUM_ENTRIES = 56
NUM_WRITE_PORTS = 3
NUM_QUERY_PORTS = 2
WADDR_WIDTH = 6
KEY_WIDTH = 24
KEY_MASK = (1 << KEY_WIDTH) - 1
WADDR_MASK = (1 << WADDR_WIDTH) - 1
MASK_WIDTH = NUM_ENTRIES

WRITE_PORT_FIELDS = ("enabled", "waddr", "wdata")
WRITE_BATCH_FIELDS = ("ports",)
QUERY_REQUEST_FIELDS = ("mdata", "check_line")


def _check_int(value: Any, name: str, low: int, high: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(f"{name} must be an integer, got {type(value).__name__}")
    if value < low or value > high:
        raise ValueError(f"{name}={value} outside legal range [{low}, {high}]")
    return value


def _check_bool(value: Any, name: str) -> bool:
    if not isinstance(value, bool):
        raise TypeError(f"{name} must be a bool, got {type(value).__name__}")
    return value


def _exact_mapping(mapping: Any, fields: tuple[str, ...], name: str) -> Mapping[str, Any]:
    if not isinstance(mapping, Mapping):
        raise TypeError(
            f"{name} must be a mapping with fields {fields}, got {type(mapping).__name__}"
        )
    keys = set(mapping)
    expected = set(fields)
    missing = sorted(expected - keys)
    unknown = sorted(repr(key) for key in keys - expected)
    if missing or unknown:
        details = []
        if missing:
            details.append("missing fields: " + ", ".join(missing))
        if unknown:
            details.append("unknown fields: " + ", ".join(unknown))
        raise ValueError(
            f"{name} has invalid fields ({'; '.join(details)}); "
            f"expected exactly {fields}"
        )
    return mapping


def _as_tuple(value: Any, name: str, length: int) -> tuple[Any, ...]:
    if isinstance(value, (str, bytes)) or not isinstance(value, (tuple, list)):
        raise TypeError(
            f"{name} must be a tuple or list of length {length}, got {type(value).__name__}"
        )
    if len(value) != length:
        raise ValueError(f"{name} requires exactly {length} items, got {len(value)}")
    return tuple(value)


@dataclass(frozen=True)
class WritePortCommand:
    """One physical write port's inputs for a single sampling edge."""

    enabled: bool
    waddr: int
    wdata: int

    def __post_init__(self) -> None:
        _check_bool(self.enabled, "enabled")
        _check_int(self.waddr, "waddr", 0, WADDR_MASK)
        _check_int(self.wdata, "wdata", 0, KEY_MASK)
        if self.enabled and self.waddr >= NUM_ENTRIES:
            raise ValueError(
                f"enabled write address {self.waddr} is outside the legal "
                f"slot domain 0..{NUM_ENTRIES - 1}"
            )

    @classmethod
    def from_mapping(cls, mapping: Mapping[str, Any]) -> "WritePortCommand":
        data = _exact_mapping(mapping, WRITE_PORT_FIELDS, "WritePortCommand")
        return cls(data["enabled"], data["waddr"], data["wdata"])

    @classmethod
    def from_bundle(cls, mapping: Mapping[str, Any]) -> "WritePortCommand":
        data = _exact_mapping(mapping, ("wen", "waddr", "wdata"), "WritePortCommand bundle")
        wen = data["wen"]
        if isinstance(wen, bool):
            enabled = wen
        elif isinstance(wen, int) and wen in (0, 1):
            enabled = bool(wen)
        else:
            raise ValueError(f"wen must be bool or 0/1, got {wen!r}")
        return cls(enabled, data["waddr"], data["wdata"])

    def to_mapping(self) -> dict[str, Any]:
        return {"enabled": self.enabled, "waddr": self.waddr, "wdata": self.wdata}

    def as_bundle(self) -> dict[str, int]:
        return {
            "wen": 1 if self.enabled else 0,
            "waddr": self.waddr,
            "wdata": self.wdata,
        }


@dataclass(frozen=True)
class WriteBatch:
    """All three write ports driven together for one accepted rising edge."""

    ports: tuple[WritePortCommand, WritePortCommand, WritePortCommand]

    def __post_init__(self) -> None:
        ports = _as_tuple(self.ports, "ports", NUM_WRITE_PORTS)
        for index, command in enumerate(ports):
            if not isinstance(command, WritePortCommand):
                raise TypeError(
                    f"ports[{index}] must be a WritePortCommand, "
                    f"got {type(command).__name__}"
                )
        object.__setattr__(self, "ports", ports)
        enabled = [cmd for cmd in ports if cmd.enabled]
        addresses = [cmd.waddr for cmd in enabled]
        if len(set(addresses)) != len(addresses):
            raise ValueError(
                "same-cycle enabled write addresses must be distinct: "
                f"{addresses}"
            )

    @classmethod
    def from_mapping(cls, mapping: Mapping[str, Any]) -> "WriteBatch":
        data = _exact_mapping(mapping, WRITE_BATCH_FIELDS, "WriteBatch")
        raw_ports = data["ports"]
        if isinstance(raw_ports, (str, bytes)) or not isinstance(raw_ports, (tuple, list)):
            raise TypeError(
                f"WriteBatch ports must be a tuple or list of length {NUM_WRITE_PORTS}, "
                f"got {type(raw_ports).__name__}"
            )
        if len(raw_ports) != NUM_WRITE_PORTS:
            raise ValueError(
                f"WriteBatch requires exactly {NUM_WRITE_PORTS} ports, got {len(raw_ports)}"
            )
        commands = []
        for index, raw in enumerate(raw_ports):
            if not isinstance(raw, Mapping):
                raise TypeError(
                    f"WriteBatch ports[{index}] must be a mapping, got {type(raw).__name__}"
                )
            commands.append(WritePortCommand.from_mapping(raw))
        return cls(tuple(commands))

    def to_mapping(self) -> dict[str, Any]:
        return {"ports": [command.to_mapping() for command in self.ports]}

    @classmethod
    def idle(cls) -> "WriteBatch":
        return cls(tuple(WritePortCommand(False, 0, 0) for _ in range(NUM_WRITE_PORTS)))

    @classmethod
    def single(
        cls,
        port: int,
        waddr: int,
        wdata: int,
        *,
        poison: tuple[int, int] = (0, 0),
    ) -> "WriteBatch":
        _check_int(port, "port", 0, NUM_WRITE_PORTS - 1)
        poison_addr, poison_data = _as_tuple(poison, "poison", 2)
        _check_int(poison_addr, "poison[0]", 0, WADDR_MASK)
        _check_int(poison_data, "poison[1]", 0, KEY_MASK)
        commands = []
        for index in range(NUM_WRITE_PORTS):
            if index == port:
                commands.append(WritePortCommand(True, waddr, wdata))
            else:
                commands.append(WritePortCommand(False, poison_addr, poison_data))
        return cls(tuple(commands))

    @classmethod
    def from_ports(
        cls, commands: tuple[WritePortCommand, ...] | list[WritePortCommand]
    ) -> "WriteBatch":
        ports = _as_tuple(commands, "commands", NUM_WRITE_PORTS)
        return cls(ports)

    def as_bundle(self) -> tuple[dict[str, int], ...]:
        return tuple(cmd.as_bundle() for cmd in self.ports)

    @property
    def enabled_writes(self) -> tuple[tuple[int, int, int], ...]:
        return tuple(
            (port, cmd.waddr, cmd.wdata)
            for port, cmd in enumerate(self.ports)
            if cmd.enabled
        )


@dataclass(frozen=True)
class QueryRequest:
    """Both combinational query ports' inputs for one stable sample."""

    mdata: tuple[int, int]
    check_line: tuple[int, int]

    def __post_init__(self) -> None:
        mdata = _as_tuple(self.mdata, "mdata", NUM_QUERY_PORTS)
        check_line = _as_tuple(self.check_line, "check_line", NUM_QUERY_PORTS)
        for port in range(NUM_QUERY_PORTS):
            _check_int(mdata[port], f"mdata[{port}]", 0, KEY_MASK)
            _check_int(check_line[port], f"check_line[{port}]", 0, 1)
        object.__setattr__(self, "mdata", mdata)
        object.__setattr__(self, "check_line", check_line)

    @classmethod
    def from_mapping(cls, mapping: Mapping[str, Any]) -> "QueryRequest":
        data = _exact_mapping(mapping, QUERY_REQUEST_FIELDS, "QueryRequest")
        return cls(data["mdata"], data["check_line"])

    def to_mapping(self) -> dict[str, Any]:
        return {"mdata": list(self.mdata), "check_line": list(self.check_line)}

    @classmethod
    def same(cls, key: int, check_line: int = 0) -> "QueryRequest":
        return cls((key, key), (check_line, check_line))

    @classmethod
    def idle(cls) -> "QueryRequest":
        return cls((0, 0), (0, 0))

    def as_bundle(self) -> tuple[dict[str, int], ...]:
        return tuple(
            {"mdata": self.mdata[port], "check_line": self.check_line[port]}
            for port in range(NUM_QUERY_PORTS)
        )


@dataclass(frozen=True)
class MaskSnapshot:
    """Immutable observed 2 x 56-bit mask vectors (port, slot order)."""

    slots: tuple[tuple[int, ...], tuple[int, ...]]

    def __post_init__(self) -> None:
        rows = _as_tuple(self.slots, "slots", NUM_QUERY_PORTS)
        normalized = []
        for port, row in enumerate(rows):
            bits = _as_tuple(row, f"slots[{port}]", NUM_ENTRIES)
            for slot, value in enumerate(bits):
                if isinstance(value, bool) or not isinstance(value, int) or value not in (0, 1):
                    raise ValueError(
                        f"mask port {port} slot {slot} is not a single integer bit: {value!r}"
                    )
            normalized.append(bits)
        object.__setattr__(self, "slots", tuple(normalized))

    @property
    def port_masks(self) -> tuple[int, int]:
        masks = []
        for row in self.slots:
            value = 0
            for slot, bit in enumerate(row):
                value |= (bit & 1) << slot
            masks.append(value)
        return masks[0], masks[1]

    def slot(self, port: int, index: int) -> int:
        return self.slots[port][index]


@dataclass(frozen=True)
class EdgeSnapshot:
    """Inputs and outputs captured together at one rising-edge sampling phase."""

    tick: int
    clock: int
    write: WriteBatch
    query: QueryRequest
    masks: MaskSnapshot

    def __post_init__(self) -> None:
        _check_int(self.tick, "tick", -1, 1 << 62)
        _check_int(self.clock, "clock", 0, 1)
        if not isinstance(self.write, WriteBatch):
            raise TypeError(f"write must be a WriteBatch, got {type(self.write).__name__}")
        if not isinstance(self.query, QueryRequest):
            raise TypeError(f"query must be a QueryRequest, got {type(self.query).__name__}")
        if not isinstance(self.masks, MaskSnapshot):
            raise TypeError(f"masks must be a MaskSnapshot, got {type(self.masks).__name__}")


@dataclass(frozen=True)
class QueryResponse:
    """A combinational query request paired with the stable masks sampled for it."""

    request: QueryRequest
    masks: MaskSnapshot

    def __post_init__(self) -> None:
        if not isinstance(self.request, QueryRequest):
            raise TypeError(f"request must be a QueryRequest, got {type(self.request).__name__}")
        if not isinstance(self.masks, MaskSnapshot):
            raise TypeError(f"masks must be a MaskSnapshot, got {type(self.masks).__name__}")

    @property
    def port_masks(self) -> tuple[int, int]:
        return self.masks.port_masks


@dataclass(frozen=True)
class WriteAcceptance:
    """Acceptance evidence: issued request captured at rising edge N.

    This is not a query response and not completion.  With numWDelay=2, one
    more rising edge (N+1) is still required before the new key participates in
    combinational queries.
    """

    request: WriteBatch
    edge: EdgeSnapshot

    def __post_init__(self) -> None:
        if not isinstance(self.request, WriteBatch):
            raise TypeError(f"request must be a WriteBatch, got {type(self.request).__name__}")
        if not isinstance(self.edge, EdgeSnapshot):
            raise TypeError(f"edge must be an EdgeSnapshot, got {type(self.edge).__name__}")

    @property
    def accepted(self) -> bool:
        """True when the acceptance-edge snapshot captured exactly this request."""
        return self.edge.write == self.request

    @property
    def edges_until_visible(self) -> int:
        """Rising edges still needed after edge N before queries see the write."""
        return 1

    @property
    def tick(self) -> int:
        return self.edge.tick

    @property
    def clock(self) -> int:
        return self.edge.clock

    @property
    def write(self) -> WriteBatch:
        return self.edge.write

    @property
    def query(self) -> QueryRequest:
        return self.edge.query

    @property
    def masks(self) -> MaskSnapshot:
        return self.edge.masks


@dataclass(frozen=True)
class FinishResult:
    """Completion evidence after draining accepted writes with idle inputs."""

    edge: EdgeSnapshot
    drain_cycles: int
    outstanding_writes: int
    idle_inputs_confirmed: bool

    def __post_init__(self) -> None:
        if not isinstance(self.edge, EdgeSnapshot):
            raise TypeError(f"edge must be an EdgeSnapshot, got {type(self.edge).__name__}")
        _check_int(self.drain_cycles, "drain_cycles", 0, 1 << 30)
        _check_int(self.outstanding_writes, "outstanding_writes", 0, 1 << 30)
        _check_bool(self.idle_inputs_confirmed, "idle_inputs_confirmed")

    @property
    def complete(self) -> bool:
        return self.outstanding_writes == 0 and self.idle_inputs_confirmed

    @property
    def drained(self) -> bool:
        return self.complete

    @property
    def tick(self) -> int:
        return self.edge.tick

    @property
    def clock(self) -> int:
        return self.edge.clock

    @property
    def write(self) -> WriteBatch:
        return self.edge.write

    @property
    def query(self) -> QueryRequest:
        return self.edge.query

    @property
    def masks(self) -> MaskSnapshot:
        return self.edge.masks


__all__ = [
    "EdgeSnapshot",
    "FinishResult",
    "KEY_MASK",
    "KEY_WIDTH",
    "MASK_WIDTH",
    "MaskSnapshot",
    "NUM_ENTRIES",
    "NUM_QUERY_PORTS",
    "NUM_WRITE_PORTS",
    "QueryRequest",
    "QueryResponse",
    "WADDR_MASK",
    "WADDR_WIDTH",
    "WriteAcceptance",
    "WriteBatch",
    "WritePortCommand",
]
