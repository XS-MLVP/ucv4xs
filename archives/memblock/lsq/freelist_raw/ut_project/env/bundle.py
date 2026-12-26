"""Toffee Bundle wrapper for the real BitMapFreeList_1 exported ports.

The schema mirrors the generated BitMapFreeList_1 port list exactly. Binding
checks real port existence, direction and width on the native wrapper and
rejects missing or unexpected ports, duplicate physical mappings, direction or
width drift, and duplicate driver claims instead of silently defaulting absent
fields to zero.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping

from toffee import Bundle, Field
from toffee.signals import signal_identity


class BundleContractError(ValueError):
    """Raised when the real exported DUT port contract is violated."""


@dataclass(frozen=True)
class PortSpec:
    name: str
    direction: str
    width: int
    owner_role: str


# Exact exported ports from BitMapFreeList_1.sv L46-L57 and the generated
# Picker wrapper (ut_project/dut/BitMapFreeList_1/__init__.py L42-L77).
EXPORTED_PORT_SPECS: tuple[PortSpec, ...] = (
    PortSpec("clock", "input", 1, "driver"),
    PortSpec("reset", "input", 1, "driver"),
    PortSpec("io_freeBitmap", "input", 56, "driver"),
    PortSpec("io_allocateCount", "input", 2, "driver"),
    PortSpec("io_allocateSlot_0", "output", 6, "monitor"),
    PortSpec("io_allocateSlot_1", "output", 6, "monitor"),
    PortSpec("io_allocateSlot_2", "output", 6, "monitor"),
    PortSpec("io_canAllocate_0", "output", 1, "monitor"),
    PortSpec("io_canAllocate_1", "output", 1, "monitor"),
    PortSpec("io_canAllocate_2", "output", 1, "monitor"),
)

PORT_SPECS_BY_NAME: Mapping[str, PortSpec] = {
    spec.name: spec for spec in EXPORTED_PORT_SPECS
}
EXPORTED_PORTS = tuple(spec.name for spec in EXPORTED_PORT_SPECS)
INPUT_PORTS = tuple(spec.name for spec in EXPORTED_PORT_SPECS if spec.direction == "input")
OUTPUT_PORTS = tuple(spec.name for spec in EXPORTED_PORT_SPECS if spec.direction == "output")


def _signal_width(signal: Any) -> int:
    width_getter = getattr(signal, "W", None)
    if not callable(width_getter):
        raise BundleContractError("exported port has no native width accessor W()")
    width = int(width_getter())
    # Generated Picker scalar 1-bit pins are constructed with XData(0, ...).
    return 1 if width == 0 else width


def _signal_direction(signal: Any) -> str:
    in_getter = getattr(signal, "IsInIO", None)
    out_getter = getattr(signal, "IsOutIO", None)
    if not callable(in_getter) or not callable(out_getter):
        raise BundleContractError("exported port has no native direction accessor")
    is_in = bool(in_getter())
    is_out = bool(out_getter())
    if is_in and not is_out:
        return "input"
    if is_out and not is_in:
        return "output"
    raise BundleContractError(
        f"ambiguous exported port direction: IsInIO={is_in}, IsOutIO={is_out}"
    )


def _looks_like_port(value: Any) -> bool:
    return all(
        callable(getattr(value, name, None))
        for name in ("W", "IsInIO", "IsOutIO")
    )


def exported_port_objects(dut: Any) -> dict[str, Any]:
    """Return all real exported pin objects present on the native wrapper."""
    namespace = getattr(dut, "__dict__", None)
    if not isinstance(namespace, Mapping):
        raise BundleContractError("DUT wrapper does not expose an instance port namespace")
    return {
        name: value
        for name, value in namespace.items()
        if _looks_like_port(value)
    }


def validate_exported_port_contract(dut: Any) -> dict[str, Any]:
    """Check the actual exported ports against the declared schema, strictly."""
    actual = exported_port_objects(dut)
    expected = set(EXPORTED_PORTS)
    present = set(actual)
    missing = sorted(expected - present)
    unexpected = sorted(present - expected)
    if missing:
        raise BundleContractError(
            "missing exported DUT port(s): " + ", ".join(missing)
        )
    if unexpected:
        raise BundleContractError(
            "unmapped exported DUT port(s): " + ", ".join(unexpected)
        )
    for spec in EXPORTED_PORT_SPECS:
        signal = actual[spec.name]
        width = _signal_width(signal)
        if width != spec.width:
            raise BundleContractError(
                f"{spec.name} width mismatch: expected={spec.width}, actual={width}"
            )
        direction = _signal_direction(signal)
        if direction != spec.direction:
            raise BundleContractError(
                f"{spec.name} direction mismatch: expected={spec.direction}, "
                f"actual={direction}"
            )
    return actual


class BitMapFreeListBundle(Bundle):
    """One-field-per-port Toffee Bundle over BitMapFreeList_1's exported ports."""

    __slots__ = ()
    ports = EXPORTED_PORTS
    input_ports = INPUT_PORTS
    output_ports = OUTPUT_PORTS
    port_specs = PORT_SPECS_BY_NAME

    @classmethod
    def from_dut(cls, dut: Any) -> "BitMapFreeListBundle":
        actual = validate_exported_port_contract(dut)
        schema = {
            spec.name: Field(spec.name, width=spec.width)
            for spec in EXPORTED_PORT_SPECS
        }
        bundle = cls.bind(dut, schema, path="bitmapfreelist_1")
        validate_port_bundle(bundle, actual)
        return bundle


def validate_port_bundle(bundle: Bundle, actual: Mapping[str, Any] | None = None) -> None:
    """Reject missing, unknown, wrong-direction or duplicate port ownership."""
    leaves = list(bundle.leaves())
    field_names = [path.rsplit(".", 1)[-1] for path, _ in leaves]
    if len(field_names) != len(EXPORTED_PORTS):
        missing = sorted(set(EXPORTED_PORTS) - set(field_names))
        extra = sorted(set(field_names) - set(EXPORTED_PORTS))
        raise BundleContractError(
            "bundle field count mismatch: "
            f"expected={len(EXPORTED_PORTS)}, actual={len(field_names)}, "
            f"missing={missing}, extra={extra}"
        )
    if len(set(field_names)) != len(field_names):
        raise BundleContractError("duplicate bundle field names")
    identities: dict[tuple[str, int], str] = {}
    for path, signal in leaves:
        name = path.rsplit(".", 1)[-1]
        spec = PORT_SPECS_BY_NAME.get(name)
        if spec is None:
            raise BundleContractError(f"bundle field {name} is not a real exported port")
        identity = signal_identity(signal)
        if identity in identities:
            raise BundleContractError(
                f"duplicate physical port ownership: {identities[identity]} and {name}"
            )
        identities[identity] = name
        if actual is not None:
            actual_signal = actual.get(name)
            if actual_signal is None:
                raise BundleContractError(f"missing real exported DUT port: {name}")
            if signal_identity(actual_signal) != identity:
                raise BundleContractError(
                    f"bundle field {name} is not bound to the real DUT port"
                )
        direction = _signal_direction(signal)
        if direction != spec.direction:
            raise BundleContractError(
                f"bundle field {name} direction mismatch: expected={spec.direction}, "
                f"actual={direction}"
            )
        width = _signal_width(signal)
        if width != spec.width:
            raise BundleContractError(
                f"bundle field {name} width mismatch: expected={spec.width}, actual={width}"
            )


class PortOwnership:
    """Single-owner driver claim table bound to the real DUT port identities."""

    def __init__(self, bundle: BitMapFreeListBundle):
        self.bundle = bundle
        self._drivers: dict[tuple[str, int], tuple[str, Any]] = {}
        self._monitors: dict[tuple[str, int], tuple[str, Any]] = {}

    def _signal(self, port: str) -> Any:
        try:
            signal = self.bundle[port]
        except KeyError as error:
            raise BundleContractError(f"unknown bundle port: {port}") from error
        return signal

    def claim_driver(self, port: str, owner: Any) -> None:
        spec = PORT_SPECS_BY_NAME.get(port)
        if spec is None:
            raise BundleContractError(f"unknown DUT port: {port}")
        if spec.direction != "input":
            raise BundleContractError(f"driver cannot own DUT output port: {port}")
        identity = signal_identity(self._signal(port))
        existing = self._drivers.get(identity)
        if existing is not None and existing[1] != owner:
            raise BundleContractError(
                f"claim conflict on {port}: already owned by {existing[0]!r}, "
                f"new owner {owner!r}"
            )
        self._drivers[identity] = (port, owner)

    def claim_monitor(self, port: str, owner: Any) -> None:
        spec = PORT_SPECS_BY_NAME.get(port)
        if spec is None:
            raise BundleContractError(f"unknown DUT port: {port}")
        identity = signal_identity(self._signal(port))
        existing = self._monitors.get(identity)
        if existing is not None and existing[1] != owner:
            raise BundleContractError(
                f"monitor claim conflict on {port}: already owned by "
                f"{existing[0]!r}, new owner {owner!r}"
            )
        self._monitors[identity] = (port, owner)

    def release_driver(self, port: str, owner: Any) -> None:
        identity = signal_identity(self._signal(port))
        existing = self._drivers.get(identity)
        if existing is not None and existing[1] == owner:
            del self._drivers[identity]

    def driver_owner(self, port: str) -> Any:
        identity = signal_identity(self._signal(port))
        existing = self._drivers.get(identity)
        return None if existing is None else existing[1]


def bind_port_bundle(dut: Any) -> BitMapFreeListBundle:
    """Bind the real DUT's exported ports through the strict Toffee Bundle."""
    return BitMapFreeListBundle.from_dut(dut)
