"""Port-to-Bundle binding and ownership contract for BitMapFreeList_3.

The declared ports below are copied from the real exported interface in
`BitMapFreeList_3/BitMapFreeList_3_top.sv` / `BitMapFreeList_3.sv:46-57`
and the generated native wrapper `dut/BitMapFreeList_3/__init__.py`:

* inputs: `clock` (1), `reset` (1), `io_freeBitmap` (16),
  `io_allocateCount` (2)
* outputs: `io_allocateSlot_0..2` (4 each), `io_canAllocate_0..2` (1 each)

Binding rules
-------------

* Every actual exported port must appear exactly once in `PORT_SPECS`.
  Missing fields, undeclared DUT ports and duplicate bindings raise an error
  instead of being filled with defaults.
* Each field is bound through Toffee `Bundle.bind(..., Field(...))` and then
  rechecked for direction (`IsInIO`/`IsOutIO`) and width.  In this Picker
  build the native `XData.W()` accessor reports `0` for single-bit pins
  (`clock`, `reset`, `io_canAllocate_0..2`); Toffee's public
  `signal_width()` normalises that to 1, matching the 1-bit RTL ports, and
  the raw accessor width is still recorded for audit.
* Ownership is tracked per physical port in `PortClaimRegistry`.  The clock
  belongs to the execution backend (`control`), the other inputs belong to
  the single driver (`driver`), and outputs belong to the monitor
  (`monitor`).  A second owner or an incompatible role for an already
  claimed port raises `ClaimConflictError`; duplicate field bindings raise
  `DuplicateBindingError`.

The bundle is a live view over the real DUT pins; it never reads internal
state registers and never fabricates signals that are not exported by RTL.
"""

from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType
from typing import Any, Iterable, Mapping

from toffee import Bundle, Field
from toffee.signals import signal_identity, signal_width

INPUT = "input"
OUTPUT = "output"

ROLE_CONTROL = "control"
ROLE_DRIVER = "driver"
ROLE_MONITOR = "monitor"


class PortBundleError(ValueError):
    """Base error for a Bundle/port contract mismatch."""


class MissingPortError(PortBundleError):
    """A declared port is absent from the real DUT export."""


class UndeclaredPortError(PortBundleError):
    """The real DUT exports a port that is not declared in PORT_SPECS."""


class WidthMismatchError(PortBundleError):
    """The bound pin width differs from the declared RTL width."""


class DirectionMismatchError(PortBundleError):
    """The bound pin direction or claimed role is not legal."""


class DuplicateBindingError(PortBundleError):
    """Two fields refer to the same logical or physical port."""


class ClaimConflictError(PortBundleError):
    """Two owners or roles try to claim the same physical port."""


class UnclaimedPortError(PortBundleError):
    """A required physical port has no registered owner."""


@dataclass(frozen=True)
class PortSpec:
    """One logical Bundle field mapped to one real exported DUT port."""

    name: str
    port: str
    direction: str
    width: int
    role: str

    @property
    def is_input(self) -> bool:
        return self.direction == INPUT

    @property
    def is_output(self) -> bool:
        return self.direction == OUTPUT


# One entry per real exported port; order follows BitMapFreeList_3_top.sv.
PORT_SPECS: tuple[PortSpec, ...] = (
    PortSpec("clock", "clock", INPUT, 1, ROLE_CONTROL),
    PortSpec("reset", "reset", INPUT, 1, ROLE_DRIVER),
    PortSpec("free_bitmap", "io_freeBitmap", INPUT, 16, ROLE_DRIVER),
    PortSpec("allocate_count", "io_allocateCount", INPUT, 2, ROLE_DRIVER),
    PortSpec("allocate_slot_0", "io_allocateSlot_0", OUTPUT, 4, ROLE_MONITOR),
    PortSpec("allocate_slot_1", "io_allocateSlot_1", OUTPUT, 4, ROLE_MONITOR),
    PortSpec("allocate_slot_2", "io_allocateSlot_2", OUTPUT, 4, ROLE_MONITOR),
    PortSpec("can_allocate_0", "io_canAllocate_0", OUTPUT, 1, ROLE_MONITOR),
    PortSpec("can_allocate_1", "io_canAllocate_1", OUTPUT, 1, ROLE_MONITOR),
    PortSpec("can_allocate_2", "io_canAllocate_2", OUTPUT, 1, ROLE_MONITOR),
)

PORT_SPEC_BY_NAME: Mapping[str, PortSpec] = MappingProxyType(
    {spec.name: spec for spec in PORT_SPECS}
)
PORT_SPEC_BY_PORT: Mapping[str, PortSpec] = MappingProxyType(
    {spec.port: spec for spec in PORT_SPECS}
)


def validate_port_contract(specs: Iterable[PortSpec] = PORT_SPECS) -> None:
    """Statically reject duplicate names/ports and malformed declarations."""
    specs = tuple(specs)
    if not specs:
        raise PortBundleError("PORT_SPECS must declare at least one DUT port")
    names: set[str] = set()
    ports: set[str] = set()
    for spec in specs:
        if not isinstance(spec, PortSpec):
            raise PortBundleError(f"invalid port specification: {spec!r}")
        if not spec.name or not spec.name.isidentifier():
            raise PortBundleError(f"invalid logical Bundle field name: {spec.name!r}")
        if not spec.port:
            raise PortBundleError(f"Bundle field {spec.name!r} has no physical port")
        if spec.name in names:
            raise DuplicateBindingError(f"duplicate logical Bundle field: {spec.name}")
        if spec.port in ports:
            raise DuplicateBindingError(f"duplicate physical DUT port binding: {spec.port}")
        if spec.direction not in (INPUT, OUTPUT):
            raise DirectionMismatchError(
                f"port {spec.port!r} has unknown direction {spec.direction!r}"
            )
        if not isinstance(spec.width, int) or spec.width <= 0:
            raise WidthMismatchError(
                f"port {spec.port!r} must declare a positive width, got {spec.width!r}"
            )
        expected_role = ROLE_CONTROL if spec.port == "clock" else (
            ROLE_DRIVER if spec.direction == INPUT else ROLE_MONITOR
        )
        if spec.role != expected_role:
            raise DirectionMismatchError(
                f"port {spec.port!r} direction={spec.direction} requires role "
                f"{expected_role!r}, got {spec.role!r}"
            )
        names.add(spec.name)
        ports.add(spec.port)


validate_port_contract()


def _actual_port_names(dut: Any) -> tuple[str, ...]:
    get_xport = getattr(dut, "GetXPort", None)
    if not callable(get_xport):
        raise PortBundleError("DUT does not expose GetXPort(); cannot enumerate real ports")
    xport = get_xport()
    keys = xport.GetKeys() if xport is not None else None
    if keys is None:
        raise PortBundleError("DUT xport does not expose GetKeys(); cannot enumerate real ports")
    names = tuple(str(key) for key in keys)
    if len(names) != len(set(names)):
        raise DuplicateBindingError(f"DUT xport reports duplicate port keys: {names}")
    return names


def verify_dut_ports(dut: Any) -> tuple[str, ...]:
    """Compare the real exported port list with PORT_SPECS (no silent fill)."""
    actual = _actual_port_names(dut)
    actual_set = set(actual)
    declared = [spec.port for spec in PORT_SPECS]
    missing = [port for port in declared if port not in actual_set]
    if missing:
        raise MissingPortError(
            "real DUT is missing declared port(s): " + ", ".join(missing)
        )
    undeclared = [port for port in actual if port not in PORT_SPEC_BY_PORT]
    if undeclared:
        raise UndeclaredPortError(
            "real DUT exports undeclared port(s) that are not bound/observed: "
            + ", ".join(undeclared)
        )
    return actual


def _check_signal(dut: Any, spec: PortSpec) -> int | None:
    """Verify one real pin's presence, direction, width and return raw W()."""
    if not hasattr(dut, spec.port):
        raise MissingPortError(f"real DUT has no attribute for port {spec.port!r}")
    signal = getattr(dut, spec.port)
    is_in_io = getattr(signal, "IsInIO", None)
    is_out_io = getattr(signal, "IsOutIO", None)
    if not callable(is_in_io) or not callable(is_out_io):
        raise DirectionMismatchError(
            f"port {spec.port!r} does not expose IsInIO/IsOutIO direction metadata"
        )
    is_in = bool(is_in_io())
    is_out = bool(is_out_io())
    if spec.is_input and not (is_in and not is_out):
        raise DirectionMismatchError(
            f"port {spec.port!r} is declared input but reports in={is_in}, out={is_out}"
        )
    if spec.is_output and not (is_out and not is_in):
        raise DirectionMismatchError(
            f"port {spec.port!r} is declared output but reports in={is_in}, out={is_out}"
        )
    w_getter = getattr(signal, "W", None)
    raw_width = int(w_getter()) if callable(w_getter) else None
    normalized = signal_width(signal)
    if normalized != spec.width:
        raise WidthMismatchError(
            f"port {spec.port!r} width mismatch: declared={spec.width}, "
            f"actual={normalized} (raw W()={raw_width})"
        )
    if raw_width not in (None, 0, spec.width):
        raise WidthMismatchError(
            f"port {spec.port!r} raw XData width {raw_width} conflicts with "
            f"declared RTL width {spec.width}"
        )
    if raw_width == 0 and spec.width != 1:
        raise WidthMismatchError(
            f"port {spec.port!r} reports raw W()=0 for a {spec.width}-bit port"
        )
    return raw_width


def _build_views(full: Bundle) -> tuple[Bundle, Bundle, Bundle]:
    control = Bundle(
        {"clock": full["clock"]}, path="bitmap_free_list.control"
    )
    driver = Bundle(
        {spec.name: full[spec.name] for spec in PORT_SPECS if spec.role == ROLE_DRIVER},
        path="bitmap_free_list.driver",
    )
    monitor = Bundle(
        {spec.name: full[spec.name] for spec in PORT_SPECS if spec.role == ROLE_MONITOR},
        path="bitmap_free_list.monitor",
    )
    covered = list(control) + list(driver) + list(monitor)
    expected = [spec.name for spec in PORT_SPECS]
    if sorted(covered) != sorted(expected) or len(covered) != len(set(covered)):
        raise DuplicateBindingError(
            "port views must partition the declared Bundle fields exactly once"
        )
    return control, driver, monitor


@dataclass(frozen=True)
class PortClaim:
    """Ownership record for one physical DUT port."""

    port: str
    owner: str
    role: str


class PortClaimRegistry:
    """Track exactly one owner/role per physical DUT port."""

    def __init__(self) -> None:
        self._claims: dict[str, PortClaim] = {}

    @property
    def claims(self) -> Mapping[str, PortClaim]:
        return MappingProxyType(self._claims)

    def claim(
        self,
        port: str,
        owner: str,
        *,
        role: str | None = None,
    ) -> PortClaim:
        spec = PORT_SPEC_BY_PORT.get(port)
        if spec is None:
            raise PortBundleError(f"cannot claim unknown DUT port {port!r}")
        if not isinstance(owner, str) or not owner.strip():
            raise PortBundleError("claim owner must be a nonempty component name")
        effective_role = spec.role if role is None else role
        if effective_role != spec.role:
            raise DirectionMismatchError(
                f"role {effective_role!r} cannot own {spec.direction} port {port!r}; "
                f"expected {spec.role!r}"
            )
        existing = self._claims.get(port)
        if existing is not None:
            if existing.owner != owner or existing.role != effective_role:
                raise ClaimConflictError(
                    f"claim conflict for DUT port {port!r}: already owned by "
                    f"{existing.owner!r} ({existing.role}), refused "
                    f"{owner!r} ({effective_role})"
                )
            return existing
        claim = PortClaim(port, owner, effective_role)
        self._claims[port] = claim
        return claim

    def claim_role(self, owner: str, role: str) -> tuple[PortClaim, ...]:
        if role not in (ROLE_CONTROL, ROLE_DRIVER, ROLE_MONITOR):
            raise DirectionMismatchError(f"unknown ownership role {role!r}")
        ports = [spec.port for spec in PORT_SPECS if spec.role == role]
        if not ports:
            raise PortBundleError(f"no DUT ports declare role {role!r}")
        return tuple(self.claim(port, owner, role=role) for port in ports)

    def claim_bundle(
        self, bundle: "DUTPortBundle", owner: str, *, role: str
    ) -> tuple[PortClaim, ...]:
        if not isinstance(bundle, DUTPortBundle):
            raise PortBundleError("claim_bundle requires a DUTPortBundle")
        return tuple(
            self.claim(spec.port, owner, role=role)
            for spec in PORT_SPECS
            if spec.role == role
        )

    def owner_of(self, port: str) -> str:
        try:
            return self._claims[port].owner
        except KeyError as error:
            raise UnclaimedPortError(f"DUT port {port!r} has no owner") from error

    def assert_complete(
        self, required_ports: Iterable[str] | None = None
    ) -> None:
        required = tuple(required_ports) if required_ports is not None else tuple(
            spec.port for spec in PORT_SPECS
        )
        missing = [port for port in required if port not in self._claims]
        if missing:
            raise UnclaimedPortError(
                "DUT ports without a registered owner: " + ", ".join(missing)
            )


class DUTPortBundle:
    """Real DUT ports bound once through Toffee Bundle with unique ownership."""

    def __init__(
        self,
        dut: Any,
        full: Bundle,
        control: Bundle,
        driver: Bundle,
        monitor: Bundle,
        raw_widths: Mapping[str, int | None],
        claims: PortClaimRegistry,
    ) -> None:
        self.dut = dut
        self.full = full
        self.control = control
        self.driver = driver
        self.monitor = monitor
        self.specs: Mapping[str, PortSpec] = PORT_SPEC_BY_NAME
        self.raw_widths: Mapping[str, int | None] = MappingProxyType(dict(raw_widths))
        self.claims = claims

    def sample(self):
        """Sample the immutable full-port BundleValue snapshot."""
        return self.full.sample()

    def sample_monitor(self):
        """Sample only monitor-owned (output) fields."""
        return self.monitor.sample()

    def sample_driver(self):
        """Sample only driver-owned input fields (passive input snapshot)."""
        return self.driver.sample()

    def drive(self, values: Mapping[str, Any]) -> None:
        """Drive the single driver's owned input subset (never outputs/clock)."""
        self.driver.drive(dict(values))

    def claim_control(self, owner: str) -> tuple[PortClaim, ...]:
        return self.claims.claim_role(owner, ROLE_CONTROL)

    def claim_driver(self, owner: str) -> tuple[PortClaim, ...]:
        return self.claims.claim_role(owner, ROLE_DRIVER)

    def claim_monitor(self, owner: str) -> tuple[PortClaim, ...]:
        return self.claims.claim_role(owner, ROLE_MONITOR)

    def assert_claims_complete(self) -> None:
        self.claims.assert_complete()


def bind_dut_ports(
    dut: Any, *, claims: PortClaimRegistry | None = None
) -> DUTPortBundle:
    """Bind every real DUT port through Toffee Bundle and verify the contract."""
    validate_port_contract()
    verify_dut_ports(dut)
    raw_widths: dict[str, int | None] = {}
    identities: dict[tuple[str, int], str] = {}
    for spec in PORT_SPECS:
        raw_widths[spec.name] = _check_signal(dut, spec)
        identity = signal_identity(getattr(dut, spec.port))
        if identity in identities:
            raise DuplicateBindingError(
                f"DUT ports {identities[identity]!r} and {spec.port!r} share the "
                "same physical signal identity"
            )
        identities[identity] = spec.port

    schema = {
        spec.name: Field(spec.port, spec.width)
        for spec in PORT_SPECS
    }
    full = Bundle.bind(dut, schema, path="bitmap_free_list.bundle")
    logical = list(full.fields)
    declared_logical = [spec.name for spec in PORT_SPECS]
    if logical != declared_logical:
        missing = [name for name in declared_logical if name not in logical]
        extra = [name for name in logical if name not in declared_logical]
        raise MissingPortError(
            f"Bundle field mismatch: missing={missing}, extra={extra}"
        )
    control, driver, monitor = _build_views(full)
    return DUTPortBundle(
        dut,
        full,
        control,
        driver,
        monitor,
        raw_widths,
        claims if claims is not None else PortClaimRegistry(),
    )


__all__ = [
    "DUTPortBundle",
    "PortClaim",
    "PortClaimRegistry",
    "PortSpec",
    "PORT_SPECS",
    "PORT_SPEC_BY_NAME",
    "PORT_SPEC_BY_PORT",
    "INPUT",
    "OUTPUT",
    "ROLE_CONTROL",
    "ROLE_DRIVER",
    "ROLE_MONITOR",
    "PortBundleError",
    "MissingPortError",
    "UndeclaredPortError",
    "WidthMismatchError",
    "DirectionMismatchError",
    "DuplicateBindingError",
    "ClaimConflictError",
    "UnclaimedPortError",
    "bind_dut_ports",
    "validate_port_contract",
    "verify_dut_ports",
]
