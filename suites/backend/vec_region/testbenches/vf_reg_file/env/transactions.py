"""Transaction types for the clocked VfRegFile environment.

The DUT has no ready/valid, response or identity ports.  A transaction is the
complete set of inputs sampled on one rising edge: seven write ports and
fourteen read addresses.  The transaction validates its legal domain at
construction time so an out-of-range address or payload never reaches a pin.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Iterable, Mapping

ADDR_WIDTH = 7
DATA_WIDTH = 128
WRITE_PORT_COUNT = 7
READ_PORT_COUNT = 14
DEBUG_PORT_COUNT = 128
ADDR_LIMIT = 1 << ADDR_WIDTH
DATA_LIMIT = 1 << DATA_WIDTH


class TransactionError(ValueError):
    """A transaction field is outside the legal domain of this DUT."""


def _check_int(name: str, value: object, upper: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise TransactionError(f"{name} must be an integer: {value!r}")
    if value < 0 or value >= upper:
        raise TransactionError(f"{name} out of range [0, {upper}): {value}")
    return value


def _check_port(label: str, value: object, count: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise TransactionError(f"{label} must be an integer: {value!r}")
    if value < 0 or value >= count:
        raise TransactionError(f"{label} out of range [0, {count}): {value}")
    return value


@dataclass(frozen=True)
class WritePort:
    """One write port; ``wen=0`` keeps the port inactive for this edge."""

    wen: int
    addr: int
    data: int

    def __post_init__(self) -> None:
        _check_int("wen", self.wen, 2)
        _check_int("addr", self.addr, ADDR_LIMIT)
        _check_int("data", self.data, DATA_LIMIT)


@dataclass(frozen=True)
class CycleRequest:
    """All inputs presented to one clock rising edge."""

    writes: tuple[WritePort, ...]
    read_addrs: tuple[int, ...]

    def __post_init__(self) -> None:
        if len(self.writes) != WRITE_PORT_COUNT:
            raise TransactionError(
                f"writes requires {WRITE_PORT_COUNT} ports, got {len(self.writes)}"
            )
        if len(self.read_addrs) != READ_PORT_COUNT:
            raise TransactionError(
                f"read_addrs requires {READ_PORT_COUNT} ports, "
                f"got {len(self.read_addrs)}"
            )
        for index, value in enumerate(self.read_addrs):
            _check_int(f"read_addrs[{index}]", value, ADDR_LIMIT)
        for index, write in enumerate(self.writes):
            if not isinstance(write, WritePort):
                raise TransactionError(
                    f"writes[{index}] must be a WritePort, got {type(write).__name__}"
                )

    @property
    def offered_write_ports(self) -> tuple[int, ...]:
        """Port indexes that offer a write on this edge (``wen=1``).

        A ``wen=0`` port is idle, not an offered transaction.  The DUT has no
        ready/backpressure, so every offered write is accepted on the same edge.
        """

        return tuple(
            index for index, port in enumerate(self.writes) if port.wen == 1
        )

    @property
    def accepted_write_ports(self) -> tuple[int, ...]:
        """Port indexes the DUT commits on this edge (identical to offered)."""

        return self.offered_write_ports

    @classmethod
    def idle(cls) -> "CycleRequest":
        return cls(
            writes=tuple(WritePort(0, 0, 0) for _ in range(WRITE_PORT_COUNT)),
            read_addrs=tuple(0 for _ in range(READ_PORT_COUNT)),
        )

    @classmethod
    def build(
        cls,
        *,
        writes: Iterable[WritePort] = (),
        read_addrs: Iterable[int] = (),
    ) -> "CycleRequest":
        write_list = list(writes)
        addr_list = list(read_addrs)
        write_list.extend(
            WritePort(0, 0, 0)
            for _ in range(WRITE_PORT_COUNT - len(write_list))
        )
        addr_list.extend(0 for _ in range(READ_PORT_COUNT - len(addr_list)))
        return cls(writes=tuple(write_list), read_addrs=tuple(addr_list))

    def drive_value(self) -> dict[str, object]:
        """Encode the transaction into the nested Bundle shape of the inputs."""

        return {
            "write_ports": tuple(
                {"wen": port.wen, "addr": port.addr, "data": port.data}
                for port in self.writes
            ),
            "read_addrs": self.read_addrs,
        }


IDLE_INPUT = CycleRequest.idle().drive_value()


@dataclass(frozen=True)
class CycleObservation:
    """Immutable post-edge snapshot; one entry per read port and debug index."""

    cycle: int
    read_data: tuple[int, ...]
    debug: tuple[int, ...]

    def read(self, port: int) -> int:
        if not 0 <= port < READ_PORT_COUNT:
            raise IndexError(f"read port out of range: {port}")
        return self.read_data[port]

    def snapshot(self, index: int) -> int:
        if not 0 <= index < len(self.debug):
            raise IndexError(f"debug snapshot index out of range: {index}")
        return self.debug[index]


_REQUEST_FIELDS = frozenset({"writes", "read_addrs"})


def make_cycle_request(fields: Mapping[str, object]) -> "CycleRequest":
    """Build a request from a mapping, rejecting unknown or missing fields.

    A future stimulus table or adapter may hand the environment a mapping.  This
    entry point refuses to drop an unknown key or to fill a missing field with a
    default, so a mistyped driver table cannot silently drive zeros onto the
    real pins.
    """

    if not isinstance(fields, Mapping):
        raise TransactionError(
            f"cycle request fields must be a mapping, got {type(fields).__name__}"
        )
    keys = set(fields)
    unknown = sorted(keys - _REQUEST_FIELDS)
    missing = sorted(_REQUEST_FIELDS - keys)
    if unknown or missing:
        raise TransactionError(
            f"cycle request field mismatch: unknown={unknown} missing={missing}"
        )
    return CycleRequest(
        writes=tuple(fields["writes"]),
        read_addrs=tuple(fields["read_addrs"]),
    )


class TransactionPhase(str, Enum):
    """Lifecycle phases of one cycle transaction through the environment API."""

    EMITTED = "emitted"
    ACCEPTED = "accepted"
    RESPONDED = "responded"
    COMPLETED = "completed"


@dataclass(frozen=True)
class WriteTransaction:
    """One accepted write as offered by a test (the emission payload)."""

    port: int
    addr: int
    data: int

    def __post_init__(self) -> None:
        _check_port("write port", self.port, WRITE_PORT_COUNT)
        _check_int("addr", self.addr, ADDR_LIMIT)
        _check_int("data", self.data, DATA_LIMIT)

    def to_port(self) -> WritePort:
        return WritePort(1, self.addr, self.data)


@dataclass(frozen=True)
class ReadTransaction:
    """One read address as offered by a test (the emission payload)."""

    port: int
    addr: int

    def __post_init__(self) -> None:
        _check_port("read port", self.port, READ_PORT_COUNT)
        _check_int("addr", self.addr, ADDR_LIMIT)


@dataclass(frozen=True)
class CycleOutcome:
    """Emission, acceptance, response and completion for one driven edge.

    ``request`` is what the test emitted.  ``accepted_write_ports`` records the
    writes the DUT committed on the edge (read addresses are captured every edge
    and the DUT has no ready/backpressure).  ``observation`` is the sampled
    response.  A response only becomes completion when the caller has compared
    it and calls :meth:`complete`; the environment never invents a response to
    settle an obligation.
    """

    request: CycleRequest
    observation: CycleObservation
    accepted_write_ports: tuple[int, ...]
    phase: TransactionPhase = TransactionPhase.RESPONDED

    @property
    def emitted(self) -> bool:
        return True

    @property
    def accepted(self) -> bool:
        return True

    @property
    def responded(self) -> bool:
        return True

    @property
    def completed(self) -> bool:
        return self.phase is TransactionPhase.COMPLETED

    def complete(self) -> "CycleOutcome":
        """Mark this response as settled after the caller compared it."""

        if self.phase is TransactionPhase.COMPLETED:
            return self
        return CycleOutcome(
            request=self.request,
            observation=self.observation,
            accepted_write_ports=self.accepted_write_ports,
            phase=TransactionPhase.COMPLETED,
        )

    def read(self, port: int) -> int:
        return self.observation.read(port)

    def snapshot(self, index: int) -> int:
        return self.observation.snapshot(index)
