"""Toffee Bundle over the real exported ports of the native VfRegFile DUT.

The schema is derived from the accepted design specification
(``docs/spec/design/VfRegFile.md``): one clock, seven write ports,
fourteen read ports and one hundred twenty-eight debug snapshot outputs.

Binding goes through ``Bundle.bind`` so a missing port, a width mismatch or a
value that is not a real DUT pin fails immediately instead of being replaced
with a default zero.  ``verify_bundle`` additionally checks the direction of
every bound leaf against the exported DUT and rejects duplicate leaves, and
``PortOwnership`` rejects two owners claiming one physical port.
"""

from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType
from typing import Iterable, Mapping

from toffee import Bundle, Field
from toffee.data import signal_width

WRITE_PORT_COUNT = 7
READ_PORT_COUNT = 14
DEBUG_PORT_COUNT = 128
ADDR_WIDTH = 7
DATA_WIDTH = 128
BUNDLE_PATH = "VfRegFile"

INPUT = "in"
OUTPUT = "out"


class BundlePortError(ValueError):
    """The exported DUT ports do not match the bound Bundle."""


class PortClaimError(RuntimeError):
    """A physical port is claimed by more than one owner."""


class UnknownPortError(KeyError):
    """An owner claimed a port that the Bundle does not expose."""


@dataclass(frozen=True)
class PortSpec:
    """Logical Bundle path, physical DUT pin, DUT-relative direction and width."""

    logical: str
    physical: str
    direction: str
    width: int


def _leaf_specs() -> tuple[PortSpec, ...]:
    specs: list[PortSpec] = [PortSpec("clock", "clock", INPUT, 1)]
    for index in range(READ_PORT_COUNT):
        specs.append(
            PortSpec(
                f"read_ports[{index}].addr",
                f"io_readPorts_{index}_addr",
                INPUT,
                ADDR_WIDTH,
            )
        )
        specs.append(
            PortSpec(
                f"read_ports[{index}].data",
                f"io_readPorts_{index}_data",
                OUTPUT,
                DATA_WIDTH,
            )
        )
    for index in range(WRITE_PORT_COUNT):
        specs.append(
            PortSpec(
                f"write_ports[{index}].wen",
                f"io_writePorts_{index}_wen",
                INPUT,
                1,
            )
        )
        specs.append(
            PortSpec(
                f"write_ports[{index}].addr",
                f"io_writePorts_{index}_addr",
                INPUT,
                ADDR_WIDTH,
            )
        )
        specs.append(
            PortSpec(
                f"write_ports[{index}].data",
                f"io_writePorts_{index}_data",
                INPUT,
                DATA_WIDTH,
            )
        )
    for index in range(DEBUG_PORT_COUNT):
        specs.append(
            PortSpec(
                f"debug[{index}]",
                f"io_debug_all_rdata_{index}",
                OUTPUT,
                DATA_WIDTH,
            )
        )
    return tuple(specs)


LEAF_SPECS = _leaf_specs()
EXPECTED_PORTS: Mapping[str, PortSpec] = MappingProxyType(
    {spec.physical: spec for spec in LEAF_SPECS}
)
EXPECTED_INPUTS = tuple(
    spec.physical for spec in LEAF_SPECS if spec.direction == INPUT
)
EXPECTED_OUTPUTS = tuple(
    spec.physical for spec in LEAF_SPECS if spec.direction == OUTPUT
)


def _read_port_schema(index: int) -> dict[str, Field]:
    return {
        "addr": Field(f"io_readPorts_{index}_addr", ADDR_WIDTH),
        "data": Field(f"io_readPorts_{index}_data", DATA_WIDTH),
    }


def _write_port_schema(index: int) -> dict[str, Field]:
    return {
        "wen": Field(f"io_writePorts_{index}_wen", 1),
        "addr": Field(f"io_writePorts_{index}_addr", ADDR_WIDTH),
        "data": Field(f"io_writePorts_{index}_data", DATA_WIDTH),
    }


BUNDLE_SCHEMA: Mapping[str, object] = {
    "clock": Field("clock", 1),
    "read_ports": [
        _read_port_schema(index) for index in range(READ_PORT_COUNT)
    ],
    "write_ports": [
        _write_port_schema(index) for index in range(WRITE_PORT_COUNT)
    ],
    "debug": [
        Field(f"io_debug_all_rdata_{index}", DATA_WIDTH)
        for index in range(DEBUG_PORT_COUNT)
    ],
}


def _is_pin(value: object) -> bool:
    return all(
        callable(getattr(value, attribute, None))
        for attribute in ("IsOutIO", "W", "U")
    )


def exported_ports(dut: object) -> dict[str, object]:
    """Return every exported clock/io_* pin of the native DUT by physical name."""

    pins: dict[str, object] = {}
    for name in dir(dut):
        if name != "clock" and not name.startswith("io_"):
            continue
        try:
            value = getattr(dut, name)
        except Exception:  # noqa: BLE001 - a property that cannot be read is not a pin
            continue
        if _is_pin(value):
            pins[name] = value
    return pins


def _logical_path(leaf_path: str) -> str:
    prefix = f"{BUNDLE_PATH}."
    if not leaf_path.startswith(prefix):
        raise BundlePortError(
            f"Bundle leaf {leaf_path!r} is outside the {BUNDLE_PATH} root"
        )
    return leaf_path[len(prefix):]


def verify_bundle(dut: object, bundle: Bundle) -> None:
    """Fail on missing/extra ports, width or direction drift and duplicate leaves."""

    pins = exported_ports(dut)
    missing = sorted(set(EXPECTED_PORTS) - set(pins))
    extra = sorted(set(pins) - set(EXPECTED_PORTS))
    if missing or extra:
        raise BundlePortError(
            f"exported ports differ from the accepted contract: missing={missing} "
            f"extra={extra}"
        )

    leaves = list(bundle.leaves())
    if len(leaves) != len(LEAF_SPECS):
        raise BundlePortError(
            f"Bundle exposes {len(leaves)} leaves, contract requires "
            f"{len(LEAF_SPECS)}"
        )
    seen_paths: set[str] = set()
    seen_ports: set[str] = set()
    for (leaf_path, signal), spec in zip(leaves, LEAF_SPECS):
        logical = _logical_path(leaf_path)
        if logical != spec.logical:
            raise BundlePortError(
                f"Bundle leaf order drifted: expected {spec.logical!r} at "
                f"{leaf_path!r}"
            )
        if logical in seen_paths or spec.physical in seen_ports:
            raise BundlePortError(
                f"duplicate Bundle ownership for {spec.physical!r}"
            )
        seen_paths.add(logical)
        seen_ports.add(spec.physical)
        width = signal_width(signal)
        if width != spec.width:
            raise BundlePortError(
                f"{logical} width mismatch: contract={spec.width}, actual={width}"
            )
        direction = OUTPUT if signal.IsOutIO() else INPUT
        if direction != spec.direction:
            raise BundlePortError(
                f"{logical} direction mismatch: contract={spec.direction}, "
                f"actual={direction}"
            )


def build_bundle(dut: object) -> Bundle:
    """Bind every contract port once and validate the live DUT against it."""

    bundle = Bundle.bind(dut, BUNDLE_SCHEMA, path=BUNDLE_PATH)
    verify_bundle(dut, bundle)
    return bundle


def _normalize_ports(ports: Iterable[str] | str) -> tuple[str, ...]:
    if isinstance(ports, str):
        return (ports,)
    return tuple(ports)


class PortOwnership:
    """Single-owner claim registry for the physical DUT pins.

    The registry is the boundary that turns a duplicate claim or an unknown port
    into an error.  It deliberately does not default, rename or silently replace
    any pin, so a driver cannot obtain a zero-filled alias.
    """

    def __init__(self) -> None:
        self._owners: dict[str, str] = {}

    def claim(self, owner: str, ports: Iterable[str] | str) -> None:
        if not isinstance(owner, str) or not owner:
            raise ValueError("port owner must be a nonempty string")
        names = _normalize_ports(ports)
        if not names:
            raise ValueError("an owner must claim at least one port")
        unknown = sorted(set(names) - set(EXPECTED_PORTS))
        if unknown:
            raise UnknownPortError(
                f"unknown port claim by {owner!r}: {unknown}"
            )
        conflicts = sorted(
            name
            for name in names
            if name in self._owners and self._owners[name] != owner
        )
        if conflicts:
            details = ", ".join(
                f"{name}->{self._owners[name]}" for name in conflicts
            )
            raise PortClaimError(
                f"{owner!r} conflicts with an existing claim: {details}"
            )
        for name in names:
            self._owners[name] = owner

    def release(self, owner: str) -> None:
        self._owners = {
            name: current
            for name, current in self._owners.items()
            if current != owner
        }

    def owner_of(self, port: str) -> str | None:
        if port not in EXPECTED_PORTS:
            raise UnknownPortError(f"unknown port: {port!r}")
        return self._owners.get(port)

    def unclaimed(self) -> tuple[str, ...]:
        return tuple(
            name for name in EXPECTED_PORTS if name not in self._owners
        )

    @property
    def claims(self) -> Mapping[str, str]:
        return MappingProxyType(dict(self._owners))
