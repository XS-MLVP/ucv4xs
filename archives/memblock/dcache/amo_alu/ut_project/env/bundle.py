"""Toffee Bundle and single-owner claim contract for the real AMOALU DUT.

Port map (source: `ut_project/docs/spec/design/AMOALU.md` port table,
`AMOALU/AMOALU.sv#L2-L8`):

=====================  ========  =====  =====================================
port                   dir       width  meaning
=====================  ========  =====  =====================================
`io_mask`              input     8      byte mask, one bit per 8-bit byte lane
`io_cmd`               input     5      opcode
`io_lhs`               input     64     left operand
`io_rhs`               input     64     right operand
`io_out`               output    64     byte-masked result
=====================  ========  =====  =====================================

AMOALU is purely combinational: there is no clock, reset, valid/ready
handshake, backpressure or state.  The Chisel source declares an internal
`out_unmasked` result, but the generated `AMOALU.sv` does not export it
(O-UNMASKED).  That field is intentionally absent from this bundle: it is
neither fabricated nor silently zero-filled.

Ownership rules enforced here:

* every field of the real DUT is checked for presence, direction and width
  before a Toffee `Bundle` is bound; missing fields, unexpected exported
  ports, direction mismatches and width mismatches raise
  `BundleBindingError`;
* only the four input ports can be claimed for driving, and each input port
  has exactly one owner at a time; a second claim (duplicate drive or claim
  conflict) raises `PortOwnershipError`;
* output ports are monitor-only and can never be claimed by a driver;
* `drive_inputs()` requires a complete input mapping owned by the claiming
  driver, so absent fields are rejected instead of being filled with zeros.
"""

from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType
from typing import Any, Iterable, Mapping

from toffee import Bundle, Field


class BundleBindingError(ValueError):
    """Raised when the real DUT ports do not match the AMOALU port contract."""


class MissingPortError(BundleBindingError):
    """Raised when a required exported port is absent from the DUT."""


class DirectionMismatchError(BundleBindingError):
    """Raised when a port direction does not match the contract."""


class WidthMismatchError(BundleBindingError):
    """Raised when a port width does not match the contract."""


class PortOwnershipError(RuntimeError):
    """Raised on duplicate driver claim, claim conflict or illegal release."""


@dataclass(frozen=True)
class PortSpec:
    """Declared direction and width of one real exported AMOALU port."""

    name: str
    direction: str
    width: int
    semantic: str


AMOALU_PORT_SPECS: tuple[PortSpec, ...] = (
    PortSpec("io_mask", "input", 8, "byte mask, one bit per 8-bit lane"),
    PortSpec("io_cmd", "input", 5, "operation code"),
    PortSpec("io_lhs", "input", 64, "left 64-bit operand"),
    PortSpec("io_rhs", "input", 64, "right 64-bit operand"),
    PortSpec("io_out", "output", 64, "byte-masked combinational result"),
)

AMOALU_PORT_SPEC_BY_NAME: Mapping[str, PortSpec] = MappingProxyType(
    {spec.name: spec for spec in AMOALU_PORT_SPECS}
)
AMOALU_INPUT_PORTS: tuple[str, ...] = tuple(
    spec.name for spec in AMOALU_PORT_SPECS if spec.direction == "input"
)
AMOALU_OUTPUT_PORTS: tuple[str, ...] = tuple(
    spec.name for spec in AMOALU_PORT_SPECS if spec.direction == "output"
)
AMOALU_ALL_PORTS: tuple[str, ...] = tuple(spec.name for spec in AMOALU_PORT_SPECS)

#: Fields that must never be added to this bundle without a new port contract.
AMOALU_UNEXPORTED_FIELDS: tuple[str, ...] = ("out_unmasked",)


def _signal_width(signal: Any) -> int:
    width = getattr(signal, "W", None)
    if width is None:
        raise BundleBindingError(
            "DUT port has no width accessor (W); cannot verify port width"
        )
    if callable(width):
        width = width()
    return int(width)


def _signal_is_output(signal: Any) -> bool:
    checker = getattr(signal, "IsOutIO", None)
    if not callable(checker):
        raise BundleBindingError(
            "DUT port has no direction accessor (IsOutIO); cannot verify direction"
        )
    return bool(checker())


def _exported_port_names(dut: Any) -> tuple[str, ...] | None:
    xport_getter = getattr(dut, "GetXPort", None)
    if not callable(xport_getter):
        return None
    xport = xport_getter()
    get_keys = getattr(xport, "GetKeys", None)
    if not callable(get_keys):
        return None
    return tuple(str(name) for name in get_keys())


def validate_dut_ports(
    dut: Any, specs: Iterable[PortSpec] = AMOALU_PORT_SPECS
) -> Mapping[str, Any]:
    """Check presence, direction and width of the real exported DUT ports.

    No missing field is defaulted to zero and no unexpected exported port is
    silently ignored.  The returned mapping holds the real signal objects that
    will be bound into the Toffee Bundle.
    """

    specs = tuple(specs)
    expected_names = {spec.name for spec in specs}
    actual: dict[str, Any] = {}
    missing: list[str] = []
    for spec in specs:
        if not hasattr(dut, spec.name):
            missing.append(spec.name)
            continue
        actual[spec.name] = getattr(dut, spec.name)
    if missing:
        raise MissingPortError(
            "AMOALU bundle is missing required exported DUT port(s): "
            + ", ".join(sorted(missing))
            + "; refusing to zero-fill absent fields"
        )

    unexported = [name for name in AMOALU_UNEXPORTED_FIELDS if hasattr(dut, name)]
    if unexported:
        raise BundleBindingError(
            "DUT exposes field(s) declared unexported by the AMOALU port "
            "contract: " + ", ".join(unexported)
        )

    exported = _exported_port_names(dut)
    if exported is not None:
        extra = sorted(set(exported) - expected_names)
        if extra:
            raise BundleBindingError(
                "DUT exports port(s) outside the AMOALU port contract: "
                + ", ".join(extra)
            )
        absent_from_xport = sorted(expected_names - set(exported))
        if absent_from_xport:
            raise MissingPortError(
                "AMOALU bundle port(s) not exported by DUT XPort: "
                + ", ".join(absent_from_xport)
            )

    for spec in specs:
        signal = actual[spec.name]
        width = _signal_width(signal)
        if width != spec.width:
            raise WidthMismatchError(
                f"port {spec.name} width mismatch: "
                f"expected={spec.width}, actual={width}"
            )
        is_output = _signal_is_output(signal)
        expected_output = spec.direction == "output"
        if is_output != expected_output:
            raise DirectionMismatchError(
                f"port {spec.name} direction mismatch: "
                f"expected={spec.direction}, "
                f"actual={'output' if is_output else 'input'}"
            )
    return MappingProxyType(actual)


def port_schema() -> dict[str, Field]:
    """Build a fresh Toffee Field schema for the five AMOALU ports."""

    return {
        spec.name: Field(spec.name, spec.width) for spec in AMOALU_PORT_SPECS
    }


class PortOwnership:
    """Single-owner claim table for the real AMOALU input ports.

    A driver must claim its input ports before driving them.  Output ports are
    monitor-only and cannot be claimed.  Any duplicate claim (including a
    second claim by the same owner) or conflict with another owner raises
    `PortOwnershipError`; claims are released explicitly by the owning driver.
    """

    def __init__(self, specs: Iterable[PortSpec] = AMOALU_PORT_SPECS) -> None:
        specs = tuple(specs)
        self._directions = {spec.name: spec.direction for spec in specs}
        self._owners: dict[str, str] = {}

    @property
    def owners(self) -> Mapping[str, str]:
        return MappingProxyType(dict(self._owners))

    def _validate_names(self, ports: Iterable[str]) -> tuple[str, ...]:
        ports = tuple(ports)
        if not ports:
            raise PortOwnershipError("claim requires at least one port")
        if len(set(ports)) != len(ports):
            raise PortOwnershipError("duplicate port name in claim")
        unknown = [port for port in ports if port not in self._directions]
        if unknown:
            raise PortOwnershipError(
                "unknown port(s) in claim: " + ", ".join(sorted(unknown))
            )
        return ports

    def claim(self, owner: str, ports: Iterable[str]) -> tuple[str, ...]:
        if not isinstance(owner, str) or not owner:
            raise PortOwnershipError("claim requires a nonempty owner name")
        ports = self._validate_names(ports)
        outputs = [p for p in ports if self._directions[p] == "output"]
        if outputs:
            raise PortOwnershipError(
                "output port(s) cannot be claimed by a driver: "
                + ", ".join(outputs)
            )
        conflicts = {
            port: self._owners[port] for port in ports if port in self._owners
        }
        if conflicts:
            detail = ", ".join(
                f"{port} already claimed by {self._owners[port]}"
                for port in sorted(conflicts)
            )
            raise PortOwnershipError(
                f"driver {owner!r} claim conflict: {detail}"
            )
        for port in ports:
            self._owners[port] = owner
        return ports

    def assert_owner(self, owner: str, ports: Iterable[str]) -> None:
        ports = self._validate_names(ports)
        for port in ports:
            current = self._owners.get(port)
            if current != owner:
                raise PortOwnershipError(
                    f"driver {owner!r} does not own port {port!r} "
                    f"(current owner={current!r})"
                )

    def release(self, owner: str, ports: Iterable[str] | None = None) -> tuple[str, ...]:
        if ports is None:
            owned = tuple(
                port for port, current in self._owners.items() if current == owner
            )
            for port in owned:
                del self._owners[port]
            return owned
        ports = self._validate_names(ports)
        wrong = [
            port for port in ports if self._owners.get(port) != owner
        ]
        if wrong:
            raise PortOwnershipError(
                f"driver {owner!r} cannot release unowned port(s): "
                + ", ".join(sorted(wrong))
            )
        for port in ports:
            del self._owners[port]
        return ports


class AmoaluBundle(Bundle):
    """Toffee Bundle bound to the five real AMOALU ports with unique ownership.

    The full bundle exposes `io_mask`, `io_cmd`, `io_lhs`, `io_rhs` and
    `io_out` as live leaves.  `sample_snapshot()` returns one immutable
    same-tick snapshot of all five ports; `drive_inputs()` writes only the
    four input leaves after checking the caller's claim and the complete
    input mapping.
    """

    def __init__(self, fields: Any = None, /, *, path: str = "amoalu", **named_fields: Any) -> None:
        super().__init__(fields, path=path, **named_fields)
        if set(self.keys()) != set(AMOALU_ALL_PORTS):
            missing = sorted(set(AMOALU_ALL_PORTS) - set(self.keys()))
            extra = sorted(set(self.keys()) - set(AMOALU_ALL_PORTS))
            raise BundleBindingError(
                f"AMOALU bundle field mismatch: missing={missing}, extra={extra}"
            )
        self._path_name = path
        self._ownership = PortOwnership()
        self._inputs = Bundle(
            {name: self._fields[name] for name in AMOALU_INPUT_PORTS},
            path=f"{path}.inputs",
        )
        self._outputs = Bundle(
            {name: self._fields[name] for name in AMOALU_OUTPUT_PORTS},
            path=f"{path}.outputs",
        )

    @classmethod
    def bind_dut(cls, dut: Any, *, path: str = "amoalu") -> "AmoaluBundle":
        """Validate the real DUT ports and bind them into a Toffee Bundle."""

        validate_dut_ports(dut)
        bundle = cls.bind(dut, port_schema(), path=path)
        bundle._verify_bound_leaves()
        return bundle

    def _verify_bound_leaves(self) -> None:
        leaves = dict(self.leaves())
        if set(leaves) != {f"{self._path_name}.{name}" for name in AMOALU_ALL_PORTS}:
            raise BundleBindingError(
                "bound AMOALU bundle leaves do not match declared ports: "
                + ", ".join(sorted(leaves))
            )
        for spec in AMOALU_PORT_SPECS:
            signal = self._fields[spec.name]
            width = _signal_width(signal)
            if width != spec.width:
                raise WidthMismatchError(
                    f"bound port {spec.name} width mismatch: "
                    f"expected={spec.width}, actual={width}"
                )
            expected_output = spec.direction == "output"
            if _signal_is_output(signal) != expected_output:
                raise DirectionMismatchError(
                    f"bound port {spec.name} direction mismatch: "
                    f"expected={spec.direction}"
                )

    @property
    def ownership(self) -> PortOwnership:
        return self._ownership

    @property
    def input_fields(self) -> Bundle:
        return self._inputs

    @property
    def output_fields(self) -> Bundle:
        return self._outputs

    def claim_driver(
        self, owner: str, ports: Iterable[str] = AMOALU_INPUT_PORTS
    ) -> tuple[str, ...]:
        """Claim input ports for one driver; conflicts raise PortOwnershipError."""

        return self._ownership.claim(owner, ports)

    def release_driver(self, owner: str) -> tuple[str, ...]:
        return self._ownership.release(owner)

    def drive_inputs(
        self, values: Mapping[str, Any], *, owner: str
    ) -> None:
        """Drive all four inputs atomically as a mapping for the claimed owner.

        The mapping must contain exactly `io_mask`, `io_cmd`, `io_lhs` and
        `io_rhs`; missing or extra keys raise `ValueError` from Toffee's
        shape check, so no field is silently defaulted to zero.
        """

        self._ownership.assert_owner(owner, AMOALU_INPUT_PORTS)
        if not isinstance(values, Mapping):
            raise TypeError("drive_inputs requires a mapping of input port values")
        expected = set(AMOALU_INPUT_PORTS)
        present = set(values)
        missing = sorted(expected - present)
        extra = sorted(present - expected)
        if missing or extra:
            raise BundleBindingError(
                f"drive_inputs shape mismatch: missing={missing}, extra={extra}"
            )
        self._inputs.drive(dict(values))

    def sample_snapshot(self) -> Mapping[str, int]:
        """Read one immutable same-tick snapshot of all five ports as integers.

        All leaves are sampled from the live Bundle after combinational
        settling; an X/Z value raises instead of being coerced.
        """

        value = self.sample()
        result: dict[str, int] = {}
        for name in AMOALU_ALL_PORTS:
            logic = value[name]
            is_known = getattr(logic, "is_known", True)
            if not is_known:
                raise BundleBindingError(
                    f"sampled port {name} contains X/Z: {logic!r}"
                )
            result[name] = int(logic.as_int())
        return MappingProxyType(result)


__all__ = [
    "AMOALU_ALL_PORTS",
    "AMOALU_INPUT_PORTS",
    "AMOALU_OUTPUT_PORTS",
    "AMOALU_PORT_SPECS",
    "AMOALU_PORT_SPEC_BY_NAME",
    "AMOALU_UNEXPORTED_FIELDS",
    "AmoaluBundle",
    "BundleBindingError",
    "DirectionMismatchError",
    "MissingPortError",
    "PortOwnership",
    "PortOwnershipError",
    "PortSpec",
    "WidthMismatchError",
    "port_schema",
    "validate_dut_ports",
]
