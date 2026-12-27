"""Strict Toffee Bundle binding for the real TLRERIErrorAdapter ports."""

from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType
from typing import Any, Iterable, Mapping

from toffee.data import Bundle, Field
from toffee.signals import signal_width


class BundlePortError(RuntimeError):
    """The exported DUT port inventory does not match the declared contract."""


class PortOwnershipError(RuntimeError):
    """A driven port has duplicate or conflicting ownership."""


@dataclass(frozen=True, slots=True)
class PortSpec:
    """One exact exported port and the component responsible for it."""

    direction: str
    width: int
    owner: str


_PORT_ROWS: tuple[tuple[str, str, int, str], ...] = (
    ("clock", "input", 1, "execution_backend"),
    ("reset", "input", 1, "environment"),
    ("auto_in_a_ready", "output", 1, "monitor"),
    ("auto_in_a_valid", "input", 1, "tl_driver"),
    ("auto_in_a_bits_opcode", "input", 4, "tl_driver"),
    ("auto_in_a_bits_size", "input", 2, "tl_driver"),
    ("auto_in_a_bits_source", "input", 5, "tl_driver"),
    ("auto_in_a_bits_address", "input", 30, "tl_driver"),
    ("auto_in_a_bits_mask", "input", 8, "tl_driver"),
    ("auto_in_a_bits_data", "input", 64, "tl_driver"),
    ("auto_in_d_ready", "input", 1, "tl_driver"),
    ("auto_in_d_valid", "output", 1, "monitor"),
    ("auto_in_d_bits_opcode", "output", 4, "monitor"),
    ("auto_in_d_bits_size", "output", 2, "monitor"),
    ("auto_in_d_bits_source", "output", 5, "monitor"),
    ("auto_in_d_bits_data", "output", 64, "monitor"),
    ("io_errors_source_0_valid", "input", 1, "error_source_0"),
    ("io_errors_source_0_bits_errorPaddr", "input", 48, "error_source_0"),
    ("io_errors_source_0_bits_severity", "input", 2, "error_source_0"),
    ("io_errors_source_0_bits_errorSource", "input", 1, "error_source_0"),
    ("io_errors_source_1_valid", "input", 1, "error_source_1"),
    ("io_errors_source_1_bits_errorPaddr", "input", 48, "error_source_1"),
    ("io_errors_source_1_bits_severity", "input", 2, "error_source_1"),
    ("io_errors_source_1_bits_errorSource", "input", 1, "error_source_1"),
    ("io_errors_source_2_valid", "input", 1, "error_source_2"),
    ("io_errors_source_2_bits_errorPaddr", "input", 48, "error_source_2"),
    ("io_errors_source_2_bits_severity", "input", 2, "error_source_2"),
    ("io_errors_source_3_valid", "input", 1, "error_source_3"),
    ("io_errors_source_3_bits_errorPaddr", "input", 48, "error_source_3"),
    ("io_errors_source_3_bits_severity", "input", 2, "error_source_3"),
    ("io_errors_source_3_bits_errorSource", "input", 1, "error_source_3"),
    ("io_nmi", "output", 1, "monitor"),
    ("io_extern_interrupt", "output", 1, "monitor"),
)

PORT_SPECS: Mapping[str, PortSpec] = MappingProxyType(
    {
        name: PortSpec(direction=direction, width=width, owner=owner)
        for name, direction, width, owner in _PORT_ROWS
    }
)
INPUT_PORTS = frozenset(
    name for name, spec in PORT_SPECS.items() if spec.direction == "input"
)
OUTPUT_PORTS = frozenset(
    name for name, spec in PORT_SPECS.items() if spec.direction == "output"
)

DRIVER_PORT_GROUPS: Mapping[str, frozenset[str]] = MappingProxyType(
    {
        owner: frozenset(
            name for name, spec in PORT_SPECS.items() if spec.owner == owner
        )
        for owner in dict.fromkeys(spec.owner for spec in PORT_SPECS.values())
        if owner not in {"monitor"}
    }
)


def _field(port: str) -> Field:
    return Field(source=port, width=PORT_SPECS[port].width)


INPUT_SCHEMA: Mapping[str, Any] = MappingProxyType(
    {
        "clock": _field("clock"),
        "reset": _field("reset"),
        "a": MappingProxyType(
            {
                "valid": _field("auto_in_a_valid"),
                "bits": MappingProxyType(
                    {
                        "opcode": _field("auto_in_a_bits_opcode"),
                        "size": _field("auto_in_a_bits_size"),
                        "source": _field("auto_in_a_bits_source"),
                        "address": _field("auto_in_a_bits_address"),
                        "mask": _field("auto_in_a_bits_mask"),
                        "data": _field("auto_in_a_bits_data"),
                    }
                ),
            }
        ),
        "d": MappingProxyType({"ready": _field("auto_in_d_ready")}),
        "errors": MappingProxyType(
            {
                "source0": MappingProxyType(
                    {
                        "valid": _field("io_errors_source_0_valid"),
                        "paddr": _field("io_errors_source_0_bits_errorPaddr"),
                        "severity": _field("io_errors_source_0_bits_severity"),
                        "error_source": _field(
                            "io_errors_source_0_bits_errorSource"
                        ),
                    }
                ),
                "source1": MappingProxyType(
                    {
                        "valid": _field("io_errors_source_1_valid"),
                        "paddr": _field("io_errors_source_1_bits_errorPaddr"),
                        "severity": _field("io_errors_source_1_bits_severity"),
                        "error_source": _field(
                            "io_errors_source_1_bits_errorSource"
                        ),
                    }
                ),
                "source2": MappingProxyType(
                    {
                        "valid": _field("io_errors_source_2_valid"),
                        "paddr": _field("io_errors_source_2_bits_errorPaddr"),
                        "severity": _field("io_errors_source_2_bits_severity"),
                    }
                ),
                "source3": MappingProxyType(
                    {
                        "valid": _field("io_errors_source_3_valid"),
                        "paddr": _field("io_errors_source_3_bits_errorPaddr"),
                        "severity": _field("io_errors_source_3_bits_severity"),
                        "error_source": _field(
                            "io_errors_source_3_bits_errorSource"
                        ),
                    }
                ),
            }
        ),
    }
)

OUTPUT_SCHEMA: Mapping[str, Any] = MappingProxyType(
    {
        "a": MappingProxyType({"ready": _field("auto_in_a_ready")}),
        "d": MappingProxyType(
            {
                "valid": _field("auto_in_d_valid"),
                "bits": MappingProxyType(
                    {
                        "opcode": _field("auto_in_d_bits_opcode"),
                        "size": _field("auto_in_d_bits_size"),
                        "source": _field("auto_in_d_bits_source"),
                        "data": _field("auto_in_d_bits_data"),
                    }
                ),
            }
        ),
        "irq": MappingProxyType(
            {
                "nmi": _field("io_nmi"),
                "extern": _field("io_extern_interrupt"),
            }
        ),
    }
)


def _validate_owner_partition() -> None:
    claimed: set[str] = set()
    for owner, ports in DRIVER_PORT_GROUPS.items():
        overlap = claimed.intersection(ports)
        if overlap:
            raise PortOwnershipError(
                f"{owner} duplicates driven ports claimed elsewhere: {sorted(overlap)}"
            )
        non_inputs = ports.difference(INPUT_PORTS)
        if non_inputs:
            raise PortOwnershipError(
                f"{owner} claims non-input ports: {sorted(non_inputs)}"
            )
        claimed.update(ports)
    unclaimed = INPUT_PORTS.difference(claimed)
    if unclaimed:
        raise PortOwnershipError(
            f"driven input ports have no owner: {sorted(unclaimed)}"
        )


_validate_owner_partition()


def validate_port_inventory(
    actual: Mapping[str, tuple[str, int]],
) -> None:
    """Reject missing, unexpected, misdirected, or resized DUT ports."""

    expected = set(PORT_SPECS)
    observed = set(actual)
    errors: list[str] = []
    missing = sorted(expected - observed)
    extra = sorted(observed - expected)
    if missing:
        errors.append(f"missing DUT ports: {missing}")
    if extra:
        errors.append(f"unexpected DUT ports: {extra}")
    for name in sorted(expected.intersection(observed)):
        direction, width = actual[name]
        spec = PORT_SPECS[name]
        if direction != spec.direction:
            errors.append(
                f"{name} direction mismatch: expected={spec.direction} actual={direction}"
            )
        if width != spec.width:
            errors.append(
                f"{name} width mismatch: expected={spec.width} actual={width}"
            )
    if errors:
        raise BundlePortError("; ".join(errors))


def _actual_inventory(dut: Any) -> dict[str, tuple[str, int]]:
    xport = getattr(dut, "xport", None)
    if xport is None or not callable(getattr(xport, "GetKeys", None)):
        raise BundlePortError("DUT does not expose a Toffee/XPort port inventory")
    raw_names = list(xport.GetKeys())
    if len(raw_names) != len(set(raw_names)):
        raise BundlePortError(f"DUT exposes duplicate port names: {raw_names}")
    inventory: dict[str, tuple[str, int]] = {}
    for name in raw_names:
        signal = xport.Get(name)
        is_output = getattr(signal, "IsOutIO", None)
        if not callable(is_output):
            raise BundlePortError(f"port {name} cannot report its direction")
        direction = "output" if bool(is_output()) else "input"
        inventory[name] = (direction, signal_width(signal))
    return inventory


class ReriErrorAdapterBundle:
    """All live port views for the real TLRERIErrorAdapter DUT."""

    def __init__(self, dut: Any) -> None:
        self.dut = dut
        validate_port_inventory(_actual_inventory(dut))
        self.ports = MappingProxyType(
            {name: dut.xport.Get(name) for name in PORT_SPECS}
        )
        self.all = Bundle.bind(
            dut,
            {name: _field(name) for name in PORT_SPECS},
            path="reri_error_adapter",
        )
        self.inputs = Bundle.bind(
            dut,
            INPUT_SCHEMA,
            path="reri_error_adapter.inputs",
        )
        self.outputs = Bundle.bind(
            dut,
            OUTPUT_SCHEMA,
            path="reri_error_adapter.outputs",
        )

    def sample(self):
        """Return one immutable snapshot of every exported port."""

        return self.all.sample()


class PortClaims:
    """Atomic ownership registry used before Toffee reactor claims are made."""

    def __init__(self) -> None:
        self._owners: dict[str, str] = {}

    @property
    def owners(self) -> Mapping[str, str]:
        return MappingProxyType(dict(self._owners))

    def claim(self, owner: str, ports: Iterable[str]) -> None:
        if not owner:
            raise PortOwnershipError("claim owner cannot be empty")
        selected = tuple(dict.fromkeys(ports))
        if not selected:
            raise PortOwnershipError(f"{owner} claim must name at least one port")
        errors: list[str] = []
        for port in selected:
            spec = PORT_SPECS.get(port)
            if spec is None:
                errors.append(f"{owner} claims unknown port {port}")
                continue
            if spec.direction != "input":
                errors.append(f"{owner} cannot claim DUT output {port}")
                continue
            current = self._owners.get(port)
            if current is not None:
                errors.append(
                    f"{port} claim conflict: owner={owner} existing={current}"
                )
        if errors:
            raise PortOwnershipError("; ".join(errors))
        for port in selected:
            self._owners[port] = owner

    def release(self, owner: str) -> None:
        for port, current in tuple(self._owners.items()):
            if current == owner:
                del self._owners[port]


__all__ = [
    "BundlePortError",
    "DRIVER_PORT_GROUPS",
    "INPUT_PORTS",
    "INPUT_SCHEMA",
    "OUTPUT_PORTS",
    "OUTPUT_SCHEMA",
    "PORT_SPECS",
    "PortClaims",
    "PortOwnershipError",
    "PortSpec",
    "ReriErrorAdapterBundle",
    "validate_port_inventory",
]
