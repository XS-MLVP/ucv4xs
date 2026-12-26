"""Transaction types for the LqPAddrModule unit-test environment.

The DUT has a 3-port synchronous write channel (accepted on rising clock
edges), four combinational query-key inputs, and four per-slot comparison
mask outputs.  These dataclasses define the legal transaction domain and
immutable snapshots used across driver, monitor, model and checker.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterable, Mapping, Sequence

NUM_SLOTS = 96
WRITE_PORTS = 3
SLOT_ADDR_WIDTH = 7
KEY_WIDTH = 16
MAX_KEY = (1 << KEY_WIDTH) - 1
FULL_MASK = (1 << NUM_SLOTS) - 1

QUERY_PORT_KEYS: tuple[str, ...] = ("viol0", "viol1", "viol2", "release2")
MASK_PORT_KEYS: tuple[str, ...] = QUERY_PORT_KEYS

QUERY_KEY_FIELDS: dict[str, str] = {
    "viol0": "io_releaseViolationMdata_0",
    "viol1": "io_releaseViolationMdata_1",
    "viol2": "io_releaseViolationMdata_2",
    "release2": "io_releaseMdata_2",
}

QUERY_FIELD_NAMES: tuple[str, ...] = tuple(
    QUERY_KEY_FIELDS[key] for key in QUERY_PORT_KEYS
)

WRITE_FIELD_NAMES: tuple[str, ...] = tuple(
    f"io_{field}_{port}"
    for port in range(WRITE_PORTS)
    for field in ("wen", "waddr", "wdata")
)


class ProtocolError(RuntimeError):
    """Raised when the environment observes inputs/outputs outside the contract."""


def _require_int(name: str, value: Any, low: int, high: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(f"{name} must be an int, got {type(value).__name__}")
    if value < low or value > high:
        raise ValueError(f"{name}={value} is outside [{low}, {high}]")
    return value


def _require_field_mapping(
    values: Mapping[str, Any],
    expected_fields: Sequence[str],
    *,
    context: str,
    allow_extra: bool = False,
) -> dict[str, Any]:
    """Validate required/unknown transaction field names without coercion.

    Missing fields and (unless `allow_extra` is requested for a full DUT
    bundle snapshot) unknown fields raise explicit errors instead of being
    zero-filled or silently ignored.
    """
    if not isinstance(values, Mapping):
        raise TypeError(
            f"{context} fields must be a mapping, got {type(values).__name__}"
        )
    expected = tuple(expected_fields)
    missing = [name for name in expected if name not in values]
    if missing:
        raise ValueError(f"{context} is missing required fields: {missing}")
    if not allow_extra:
        unknown = sorted(str(name) for name in values if name not in expected)
        if unknown:
            raise ValueError(f"{context} has unknown fields: {unknown}")
    return {name: values[name] for name in expected}


@dataclass(frozen=True, slots=True)
class WritePortCommand:
    """One write port command in a clock cycle."""

    wen: int
    waddr: int
    wdata: int

    def __post_init__(self) -> None:
        _require_int("wen", self.wen, 0, 1)
        # Disabled ports are still constrained to the legal slot address domain;
        # out-of-range waddr (96..127) is explicitly out-of-domain.
        _require_int("waddr", self.waddr, 0, NUM_SLOTS - 1)
        _require_int("wdata", self.wdata, 0, MAX_KEY)


@dataclass(frozen=True, slots=True)
class WriteCycle:
    """Three write port commands accepted at one rising clock edge."""

    ports: tuple[WritePortCommand, ...]

    def __post_init__(self) -> None:
        if not isinstance(self.ports, tuple):
            object.__setattr__(self, "ports", tuple(self.ports))
        if len(self.ports) != WRITE_PORTS:
            raise ValueError(
                f"WriteCycle requires exactly {WRITE_PORTS} ports, got {len(self.ports)}"
            )
        if not all(isinstance(command, WritePortCommand) for command in self.ports):
            raise TypeError("WriteCycle ports must be WritePortCommand instances")
        enabled_addrs = [command.waddr for command in self.ports if command.wen]
        if len(set(enabled_addrs)) != len(enabled_addrs):
            raise ValueError(
                f"same-cycle enabled writes must use distinct addresses: {enabled_addrs}"
            )

    @classmethod
    def idle(cls) -> "WriteCycle":
        return cls(tuple(WritePortCommand(0, 0, 0) for _ in range(WRITE_PORTS)))

    @classmethod
    def single(cls, port: int, addr: int, data: int) -> "WriteCycle":
        _require_int("port", port, 0, WRITE_PORTS - 1)
        commands = [WritePortCommand(0, 0, 0) for _ in range(WRITE_PORTS)]
        commands[port] = WritePortCommand(1, addr, data)
        return cls(tuple(commands))

    @classmethod
    def from_rows(
        cls, rows: Sequence[tuple[int, int] | tuple[int, int, int] | None]
    ) -> "WriteCycle":
        """Build from one row per port: None=disabled, (addr,data) or (wen,addr,data)."""
        if len(rows) != WRITE_PORTS:
            raise ValueError(f"expected {WRITE_PORTS} port rows, got {len(rows)}")
        commands: list[WritePortCommand] = []
        for row in rows:
            if row is None:
                commands.append(WritePortCommand(0, 0, 0))
            elif len(row) == 2:
                commands.append(WritePortCommand(1, row[0], row[1]))
            elif len(row) == 3:
                commands.append(WritePortCommand(row[0], row[1], row[2]))
            else:
                raise ValueError(f"invalid write row {row!r}")
        return cls(tuple(commands))

    @classmethod
    def from_field_values(
        cls, values: Mapping[str, Any], *, allow_extra: bool = False
    ) -> "WriteCycle":
        fields = _require_field_mapping(
            values,
            WRITE_FIELD_NAMES,
            context="WriteCycle",
            allow_extra=allow_extra,
        )
        commands = [
            WritePortCommand(
                fields[f"io_wen_{port}"],
                fields[f"io_waddr_{port}"],
                fields[f"io_wdata_{port}"],
            )
            for port in range(WRITE_PORTS)
        ]
        return cls(tuple(commands))

    def as_field_values(self) -> dict[str, int]:
        values: dict[str, int] = {}
        for port, command in enumerate(self.ports):
            values[f"io_wen_{port}"] = command.wen
            values[f"io_waddr_{port}"] = command.waddr
            values[f"io_wdata_{port}"] = command.wdata
        return values

    def enabled_ports(self) -> tuple[tuple[int, int, int], ...]:
        return tuple(
            (port, command.waddr, command.wdata)
            for port, command in enumerate(self.ports)
            if command.wen
        )

    def is_idle(self) -> bool:
        return all(not command.wen for command in self.ports)


@dataclass(frozen=True, slots=True)
class QueryKeys:
    """Four exported combinational query keys."""

    viol0: int
    viol1: int
    viol2: int
    release2: int

    def __post_init__(self) -> None:
        for name in QUERY_PORT_KEYS:
            _require_int(name, getattr(self, name), 0, MAX_KEY)

    @classmethod
    def uniform(cls, key: int) -> "QueryKeys":
        _require_int("key", key, 0, MAX_KEY)
        return cls(key, key, key, key)

    @classmethod
    def from_field_values(
        cls, values: Mapping[str, Any], *, allow_extra: bool = False
    ) -> "QueryKeys":
        fields = _require_field_mapping(
            values,
            QUERY_FIELD_NAMES,
            context="QueryKeys",
            allow_extra=allow_extra,
        )
        return cls(
            fields[QUERY_KEY_FIELDS["viol0"]],
            fields[QUERY_KEY_FIELDS["viol1"]],
            fields[QUERY_KEY_FIELDS["viol2"]],
            fields[QUERY_KEY_FIELDS["release2"]],
        )

    def as_field_values(self) -> dict[str, int]:
        return {QUERY_KEY_FIELDS[key]: getattr(self, key) for key in QUERY_PORT_KEYS}

    def as_dict(self) -> dict[str, int]:
        return {key: getattr(self, key) for key in QUERY_PORT_KEYS}


@dataclass(frozen=True, slots=True)
class MaskSnapshot:
    """Four 96-bit per-slot masks (bit s is the exported mask for slot s)."""

    viol0: int
    viol1: int
    viol2: int
    release2: int

    def __post_init__(self) -> None:
        for key in MASK_PORT_KEYS:
            _require_int(key, getattr(self, key), 0, FULL_MASK)

    def as_dict(self) -> dict[str, int]:
        return {key: getattr(self, key) for key in MASK_PORT_KEYS}

    def __getitem__(self, key: str) -> int:
        if key not in MASK_PORT_KEYS:
            raise KeyError(key)
        return getattr(self, key)


@dataclass(frozen=True, slots=True)
class OutputSnapshot:
    """Immutable combinational observation: sampled query keys and masks."""

    keys: QueryKeys
    masks: MaskSnapshot


@dataclass(frozen=True, slots=True)
class AcceptedWriteSnapshot:
    """Inputs captured at one rising clock edge (the acceptance event)."""

    cycle: WriteCycle
    keys: QueryKeys
