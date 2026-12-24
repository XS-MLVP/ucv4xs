"""Port bundle and ownership map for the real SyncDataModuleTemplate DUT.

The native picker exports 56 physical ports: `clock`, `reset`, 17 read
request/address groups (`io_ren_i`, `io_raddr_i`), 17 read data outputs
(`io_rdata_i_addr`) and one write request group (`io_wen_0`, `io_waddr_0`,
`io_wdata_0_addr`).

This module is the single mapping from semantic channels to those physical
ports.  It validates name, direction and width against the live exported DUT
before a Bundle is built, refuses a partial mapping instead of silently
defaulting missing leaves to zero, and records unique ownership for every
input leaf (one driver) and every output leaf (one observer).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterator, Mapping, Sequence

from toffee import Bundle

READ_PORT_COUNT = 17
ADDR_WIDTH = 6
DATA_WIDTH = 50

_CONTROL_OWNER = "env.timing"
_READ_REQUEST_OWNER = "env.read_request"
_READ_RESPONSE_OWNER = "env.read_monitor"
_WRITE_OWNER = "env.write_request"


class PortBindingError(ValueError):
    """The live DUT does not match the declared port contract."""


class DuplicateClaimError(PortBindingError):
    """The same physical port was claimed twice."""


@dataclass(frozen=True)
class PortSpec:
    """One physical leaf port: exported name, direction and width."""

    name: str
    direction: str  # "in" or "out"
    width: int


@dataclass(frozen=True)
class ReadPort:
    """One read port group: request plus its held data output."""

    index: int
    ren: PortSpec
    raddr: PortSpec
    rdata: PortSpec

    def leaf_specs(self) -> tuple[PortSpec, PortSpec, PortSpec]:
        return (self.ren, self.raddr, self.rdata)


@dataclass(frozen=True)
class WritePort:
    """The single write port group."""

    wen: PortSpec
    waddr: PortSpec
    wdata: PortSpec

    def leaf_specs(self) -> tuple[PortSpec, PortSpec, PortSpec]:
        return (self.wen, self.waddr, self.wdata)


CONTROL_PORTS: tuple[PortSpec, ...] = (
    PortSpec("clock", "in", 1),
    PortSpec("reset", "in", 1),
)

READ_PORTS: tuple[ReadPort, ...] = tuple(
    ReadPort(
        index=index,
        ren=PortSpec(f"io_ren_{index}", "in", 1),
        raddr=PortSpec(f"io_raddr_{index}", "in", ADDR_WIDTH),
        rdata=PortSpec(f"io_rdata_{index}_addr", "out", DATA_WIDTH),
    )
    for index in range(READ_PORT_COUNT)
)

WRITE_PORT: WritePort = WritePort(
    wen=PortSpec("io_wen_0", "in", 1),
    waddr=PortSpec("io_waddr_0", "in", ADDR_WIDTH),
    wdata=PortSpec("io_wdata_0_addr", "in", DATA_WIDTH),
)

ALL_PORTS: tuple[PortSpec, ...] = (
    CONTROL_PORTS
    + tuple(spec for port in READ_PORTS for spec in port.leaf_specs())
    + WRITE_PORT.leaf_specs()
)


def _assert_port_table_unique() -> None:
    names = [spec.name for spec in ALL_PORTS]
    duplicates = sorted({name for name in names if names.count(name) > 1})
    if duplicates:
        raise DuplicateClaimError(f"duplicate ports in the declared table: {duplicates}")


_assert_port_table_unique()


def _direction_of(signal: object) -> tuple[bool, bool]:
    is_in = bool(signal.IsInIO()) if callable(getattr(signal, "IsInIO", None)) else False
    is_out = bool(signal.IsOutIO()) if callable(getattr(signal, "IsOutIO", None)) else False
    return is_in, is_out


def validate_port(root: object, spec: PortSpec) -> object:
    """Return the live leaf for *spec* or raise :class:`PortBindingError`.

    Missing fields, wrong exported names, wrong directions and wrong widths are
    hard errors; nothing is created or zero-filled as a substitute.
    """

    try:
        signal = getattr(root, spec.name)
    except AttributeError as error:
        raise PortBindingError(f"missing exported DUT port {spec.name!r}") from error

    if not hasattr(signal, "mWidth"):
        raise PortBindingError(f"{spec.name!r} is not a picker signal leaf")

    # The generated picker encodes scalar 1-bit inputs as XData(0, In), whose
    # mWidth is 0 while the exported RTL net is one bit.  Treat only that
    # documented scalar encoding as width 1; a wider declared port must still
    # report its real width, so a truncated payload cannot pass.
    raw_width = int(signal.mWidth)
    actual_width = 1 if raw_width == 0 and spec.width == 1 else raw_width
    if actual_width != spec.width:
        raise PortBindingError(
            f"{spec.name!r} width mismatch: expected {spec.width}, actual {actual_width}"
        )

    actual_name = getattr(signal, "mName", None)
    if actual_name not in (None, "") and actual_name != spec.name:
        raise PortBindingError(
            f"{spec.name!r} exported name mismatch: signal reports {actual_name!r}"
        )

    is_in, is_out = _direction_of(signal)
    if spec.direction == "in" and not is_in:
        raise PortBindingError(f"{spec.name!r} must be an input port")
    if spec.direction == "out" and not is_out:
        raise PortBindingError(f"{spec.name!r} must be an output port")
    if is_in == is_out:
        raise PortBindingError(f"{spec.name!r} has ambiguous direction")

    return signal


def validate_ports(root: object) -> tuple[PortSpec, ...]:
    """Validate every declared leaf against the live DUT."""

    for spec in ALL_PORTS:
        validate_port(root, spec)
    return ALL_PORTS


class PortOwnership:
    """Unique driver/observer ownership for every declared physical leaf."""

    def __init__(self) -> None:
        self._drivers: dict[str, str] = {}
        self._observers: dict[str, str] = {}

    def claim_drive(self, owner: str, specs: Sequence[PortSpec]) -> None:
        for spec in specs:
            if spec.direction != "in":
                raise PortClaimError(
                    f"{owner!r} cannot drive non-input port {spec.name!r}"
                )
            previous = self._drivers.get(spec.name)
            if previous is not None:
                raise DuplicateClaimError(
                    f"{spec.name!r} already driven by {previous!r}; {owner!r} is a second driver"
                )
            self._drivers[spec.name] = owner

    def claim_observe(self, owner: str, specs: Sequence[PortSpec]) -> None:
        for spec in specs:
            if spec.direction != "out":
                raise PortClaimError(
                    f"{owner!r} cannot observe non-output port {spec.name!r}"
                )
            previous = self._observers.get(spec.name)
            if previous is not None:
                raise DuplicateClaimError(
                    f"{spec.name!r} already observed by {previous!r}; {owner!r} is a second observer"
                )
            self._observers[spec.name] = owner

    def driver_of(self, port_name: str) -> str | None:
        return self._drivers.get(port_name)

    def observer_of(self, port_name: str) -> str | None:
        return self._observers.get(port_name)

    def assert_complete(self) -> None:
        inputs = {spec.name for spec in ALL_PORTS if spec.direction == "in"}
        outputs = {spec.name for spec in ALL_PORTS if spec.direction == "out"}
        missing_inputs = sorted(inputs - self._drivers.keys())
        extra_drivers = sorted(self._drivers.keys() - inputs)
        missing_outputs = sorted(outputs - self._observers.keys())
        extra_observers = sorted(self._observers.keys() - outputs)
        if missing_inputs or extra_drivers or missing_outputs or extra_observers:
            raise PortClaimError(
                "incomplete port ownership: "
                f"missing_drivers={missing_inputs}, extra_drivers={extra_drivers}, "
                f"missing_observers={missing_outputs}, extra_observers={extra_observers}"
            )


class PortClaimError(PortBindingError):
    """An ownership claim is invalid or does not cover the declared ports."""


@dataclass(frozen=True)
class DUTBundle:
    """Validated semantic view over the real DUT plus its ownership record."""

    ports: Bundle
    ownership: PortOwnership

    @property
    def control(self) -> Bundle:
        return self.ports["control"]

    @property
    def read_ports(self) -> tuple[Bundle, ...]:
        return tuple(self.ports["read_ports"])

    @property
    def write(self) -> Bundle:
        return self.ports["write"]

    def read_port(self, index: int) -> Bundle:
        if not 0 <= index < READ_PORT_COUNT:
            raise IndexError(f"read port index out of range: {index}")
        return self.read_ports[index]

    def leaves(self) -> Iterator[tuple[str, object]]:
        yield from self.ports.leaves()

    def sample(self):
        return self.ports.sample()


def _bundle_schema() -> dict[str, object]:
    return {
        "control": {
            "clock": "clock",
            "reset": "reset",
        },
        "read_ports": tuple(
            {
                "ren": port.ren.name,
                "raddr": port.raddr.name,
                "rdata": port.rdata.name,
            }
            for port in READ_PORTS
        ),
        "write": {
            "wen": WRITE_PORT.wen.name,
            "waddr": WRITE_PORT.waddr.name,
            "wdata": WRITE_PORT.wdata.name,
        },
    }


def bind_dut(dut: object) -> DUTBundle:
    """Validate the live DUT and bind all 56 leaves through a Toffee Bundle.

    Ownership is declared once per leaf: one driver owns all input leaves of a
    channel and one observer owns all read-data outputs.  Reusing the same
    physical leaf in two channels, or claiming it twice, raises immediately.
    """

    validate_ports(dut)

    ownership = PortOwnership()
    ownership.claim_drive(_CONTROL_OWNER, CONTROL_PORTS)
    ownership.claim_drive(
        _READ_REQUEST_OWNER,
        tuple(spec for port in READ_PORTS for spec in (port.ren, port.raddr)),
    )
    ownership.claim_observe(
        _READ_RESPONSE_OWNER,
        tuple(port.rdata for port in READ_PORTS),
    )
    ownership.claim_drive(_WRITE_OWNER, WRITE_PORT.leaf_specs())
    ownership.assert_complete()

    ports = Bundle.bind(dut, _bundle_schema(), path="dut")
    return DUTBundle(ports=ports, ownership=ownership)
