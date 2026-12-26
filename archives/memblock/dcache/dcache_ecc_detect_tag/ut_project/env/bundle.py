"""Toffee Bundle binding and exclusive port ownership for DCacheEccDetect_160.

The real exported surface is fixed by DCacheEccDetect_160.sv (lines 2-8) and the
generated wrapper dut/DCacheEccDetect_160/__init__.py (lines 41-62):

    io_encoded       input  43 bits
    io_valid         input   1 bit
    io_errorMask     output 36 bits
    io_correctable   output  1 bit
    io_uncorrectable output  1 bit

Binding uses Toffee Bundle/Field against the actual DUT attributes. Missing
fields, width/direction mismatches and extra exported ports raise
BundleContractError; attempting to claim an output port or claiming a port
already owned by another driver raises PortOwnershipError. Nothing is silently
zero-filled or defaulted: drive_inputs() requires the exact input field set.

The DUT is purely combinational: no clock, reset, handshake or internal state
(design spec "时钟、复位与接口时序" and "端口与观察").
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterable, Mapping

from toffee import Bundle, Field

MISSING = object()


class BundleContractError(ValueError):
    """The real DUT surface does not match the declared bundle contract."""


class PortOwnershipError(RuntimeError):
    """A driver attempted an illegal or conflicting input-port claim."""


@dataclass(frozen=True)
class PortSpec:
    """Declared contract for one real exported DUT port."""

    name: str
    direction: str  # "input" or "output"
    width: int


# Canonical expected surface: name, direction and width match the SVG header.
PORT_SPECS: tuple[PortSpec, ...] = (
    PortSpec("io_encoded", "input", 43),
    PortSpec("io_valid", "input", 1),
    PortSpec("io_errorMask", "output", 36),
    PortSpec("io_correctable", "output", 1),
    PortSpec("io_uncorrectable", "output", 1),
)

PORT_SPEC_BY_NAME: dict[str, PortSpec] = {spec.name: spec for spec in PORT_SPECS}
INPUT_PORT_NAMES: tuple[str, ...] = tuple(
    spec.name for spec in PORT_SPECS if spec.direction == "input"
)
OUTPUT_PORT_NAMES: tuple[str, ...] = tuple(
    spec.name for spec in PORT_SPECS if spec.direction == "output"
)
PORT_NAMES: tuple[str, ...] = tuple(spec.name for spec in PORT_SPECS)

# Single source of truth for width-checked Toffee Bundle fields.
PORT_SCHEMA: dict[str, Field] = {
    spec.name: Field(source=spec.name, width=spec.width) for spec in PORT_SPECS
}
INPUT_SCHEMA: dict[str, Field] = {
    name: PORT_SCHEMA[name] for name in INPUT_PORT_NAMES
}
OUTPUT_SCHEMA: dict[str, Field] = {
    name: PORT_SCHEMA[name] for name in OUTPUT_PORT_NAMES
}


def signal_width(signal: Any) -> int:
    """Return the declared width of a real port signal (scalar width 0 means 1)."""
    getter = getattr(signal, "W", None)
    if callable(getter):
        width = int(getter())
        return 1 if width == 0 else width
    width = getattr(signal, "width", None)
    if width is not None:
        width = int(width)
        if width <= 0:
            raise BundleContractError(f"invalid signal width {width}")
        return width
    raise BundleContractError(f"cannot determine signal width for {signal!r}")


def signal_direction(signal: Any) -> str:
    """Classify a real port signal as input or output from its IO metadata."""
    is_out = getattr(signal, "IsOutIO", None)
    if callable(is_out) and is_out():
        return "output"
    is_in = getattr(signal, "IsInIO", None)
    if callable(is_in) and is_in():
        return "input"
    raise BundleContractError(f"cannot determine direction for {signal!r}")


def exported_port_names(dut: Any) -> tuple[str, ...] | None:
    """Return the real exported port keys from the wrapper XPort when available."""
    xport = getattr(dut, "xport", None)
    getter = getattr(xport, "GetKeys", None)
    if not callable(getter):
        return None
    keys = getter()
    if keys is None:
        return None
    return tuple(str(key) for key in keys)


def validate_dut_ports(dut: Any) -> dict[str, Any]:
    """Validate real DUT ports against PORT_SPECS without filling defaults.

    Returns the resolved signal objects keyed by real port name. Raises
    BundleContractError on missing port, wrong width, wrong direction or an
    unexpected extra exported port.
    """
    resolved: dict[str, Any] = {}
    for spec in PORT_SPECS:
        signal = getattr(dut, spec.name, MISSING)
        if signal is MISSING:
            raise BundleContractError(
                f"missing exported DUT port {spec.name!r}; expected {spec.direction} "
                f"{spec.width} bits"
            )
        actual_width = signal_width(signal)
        if actual_width != spec.width:
            raise BundleContractError(
                f"port {spec.name!r} width mismatch: declared={spec.width}, "
                f"actual={actual_width}"
            )
        actual_direction = signal_direction(signal)
        if actual_direction != spec.direction:
            raise BundleContractError(
                f"port {spec.name!r} direction mismatch: declared={spec.direction}, "
                f"actual={actual_direction}"
            )
        resolved[spec.name] = signal

    actual_names = exported_port_names(dut)
    if actual_names is not None:
        expected = set(PORT_NAMES)
        observed = set(actual_names)
        missing = sorted(expected - observed)
        extra = sorted(observed - expected)
        if missing or extra:
            raise BundleContractError(
                "exported port set mismatch: "
                f"missing={missing}, unexpected={extra}"
            )
    return resolved


class PortOwnership:
    """Exclusive claim registry for the real DUT port groups.

    Input ports are driven by exactly one owner at a time. Output ports are
    observed, never driven, so attempting to claim one is an explicit error.
    Unknown names are rejected instead of creating implicit fields.
    """

    def __init__(self, specs: Iterable[PortSpec] = PORT_SPECS) -> None:
        self._specs = {spec.name: spec for spec in specs}
        self._owners: dict[str, Any] = {}

    @staticmethod
    def _owner_label(owner: Any) -> str:
        name = getattr(owner, "name", None)
        return f"{name!r}" if name is not None else repr(owner)

    def claim(self, port: str, owner: Any) -> None:
        spec = self._specs.get(port)
        if spec is None:
            raise BundleContractError(
                f"cannot claim unknown DUT port {port!r}; "
                f"declared ports are {sorted(self._specs)}"
            )
        if owner is None:
            raise PortOwnershipError(f"port {port!r} requires an explicit owner")
        if spec.direction != "input":
            raise PortOwnershipError(
                f"port {port!r} is {spec.direction} and cannot be driven by "
                f"{self._owner_label(owner)}"
            )
        current = self._owners.get(port)
        if current is not None and current is not owner:
            raise PortOwnershipError(
                f"port {port!r} already claimed by {self._owner_label(current)}; "
                f"{self._owner_label(owner)} conflicts"
            )
        self._owners[port] = owner

    def claim_inputs(self, owner: Any) -> None:
        """Atomically claim every declared input port for one driver owner."""
        pending: list[str] = []
        for name in INPUT_PORT_NAMES:
            current = self._owners.get(name)
            if current is not None and current is not owner:
                raise PortOwnershipError(
                    f"port {name!r} already claimed by {self._owner_label(current)}; "
                    f"{self._owner_label(owner)} conflicts"
                )
            pending.append(name)
        for name in pending:
            self.claim(name, owner)

    def release(self, owner: Any) -> None:
        for port, current in tuple(self._owners.items()):
            if current is owner:
                del self._owners[port]

    def owner_of(self, port: str) -> Any:
        return self._owners.get(port)

    def claimed_ports(self) -> dict[str, Any]:
        return dict(self._owners)

    def validate_drivers(self) -> None:
        missing = [name for name in INPUT_PORT_NAMES if name not in self._owners]
        if missing:
            raise PortOwnershipError(
                f"input ports have no exclusive driver claim: {missing}"
            )


class DCacheEccBundle(Bundle):
    """Toffee Bundle bound to the real DCacheEccDetect_160 exported ports."""

    __slots__ = ("dut", "ownership", "input_bundle", "output_bundle")

    def __init__(self, dut: Any, *, ownership: PortOwnership | None = None) -> None:
        validate_dut_ports(dut)
        bound = Bundle.bind(dut, PORT_SCHEMA, path="dcache_ecc")
        super().__init__(dict(bound.fields), path="dcache_ecc")
        self.dut = dut
        self.ownership = ownership if ownership is not None else PortOwnership()
        self.input_bundle = Bundle.bind(dut, INPUT_SCHEMA, path="dcache_ecc.inputs")
        self.output_bundle = Bundle.bind(dut, OUTPUT_SCHEMA, path="dcache_ecc.outputs")

    def claim_input_driver(self, owner: Any) -> None:
        """Claim all input ports for a single driver; conflicts raise."""
        self.ownership.claim_inputs(owner)

    def release_input_driver(self, owner: Any) -> None:
        self.ownership.release(owner)

    def drive_inputs(self, **values: Any) -> None:
        """Drive the exact input field set; never silently zero-fill missing fields.

        Required fields: io_valid and io_encoded. Any missing or unexpected key
        raises BundleContractError before the first pin write.
        """
        expected = set(INPUT_PORT_NAMES)
        provided = set(values)
        missing = sorted(expected - provided)
        extra = sorted(provided - expected)
        if missing or extra:
            raise BundleContractError(
                "drive_inputs requires the exact input field set: "
                f"missing={missing}, unexpected={extra}"
            )
        self.input_bundle.drive(values)

    def sample_outputs(self) -> dict[str, int]:
        """Sample the three real output ports in one immutable snapshot."""
        sampled = self.output_bundle.sample()
        values = sampled.as_dict()
        return {name: int(values[name]) for name in OUTPUT_PORT_NAMES}

    def sample_snapshot(self) -> dict[str, int]:
        """Sample all five real ports in one immutable Bundle snapshot."""
        sampled = self.sample()
        values = sampled.as_dict()
        return {name: int(values[name]) for name in PORT_NAMES}


def bind_dcache_ecc_bundle(
    dut: Any, *, ownership: PortOwnership | None = None
) -> DCacheEccBundle:
    """Bind the real DUT to a validated Toffee Bundle."""
    return DCacheEccBundle(dut, ownership=ownership)
