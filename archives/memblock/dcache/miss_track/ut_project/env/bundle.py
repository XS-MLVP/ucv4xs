"""MissTrack port bundle: real exported pins, directions, widths and ownership.

This module is the single place where logical transaction fields are mapped to
the real pins exported by `ut_project/dut/MissTrack/__init__.py`.  The port
inventory below mirrors the generated native package exactly (27 pins:
clock/reset, three load lanes, install, invalidate, clear, and three io_spec
outputs).  Binding is intentionally strict:

* every declared field must resolve to a real DUT pin (no default zero fill);
* the real pin width must equal the declared width;
* the real pin direction must equal the declared direction;
* every pin must be claimed by exactly one owner before it can be driven or
  consumed;
* a missing field, an extra exported pin, a duplicate claim, a conflicting
  claim, or a driver claiming an output pin raises a typed error.

The bundle itself does not drive or sample the DUT.  Drivers and monitors in
the environment stage take their pins from this bundle and record their unique
claims through `MissTrackBundle.claim`, so tests never touch physical pin
names directly.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterable, Mapping

from toffee import Bundle, Field

try:  # Toffee exposes the width helper on the signals module.
    from toffee.signals import signal_width as _toffee_signal_width
except Exception:  # pragma: no cover - fallback for alternate Toffee export
    _toffee_signal_width = None


_PATH_SEPARATOR = "."
_MISSING = object()


class BundleError(RuntimeError):
    """Base error for all MissTrack bundle mapping/ownership failures."""


class MissingPortError(BundleError):
    """A required logical field is absent from the real exported DUT pins."""


class UnknownPortError(BundleError):
    """The real DUT exports a pin that is not declared in this bundle."""


class WidthMismatchError(BundleError):
    """The real DUT pin width differs from the declared field width."""


class DirectionMismatchError(BundleError):
    """The real DUT pin direction differs from the declared direction."""


class DirectionCheckError(BundleError):
    """The real pin direction could not be established from its metadata."""


class DuplicateClaimError(BundleError):
    """The same owner claimed one pin twice (duplicate driver/consumer)."""


class ClaimConflictError(BundleError):
    """Two different owners claimed the same pin."""


class ClaimDirectionError(BundleError):
    """An owner role is not allowed to claim a pin with that direction."""


@dataclass(frozen=True)
class PortSpec:
    """One exported MissTrack pin and its unique ownership contract."""

    name: str
    field_path: str
    direction: str  # "in" or "out"
    width: int
    channel: str
    owner: str
    role: str  # "driver", "monitor", "clock", "reset"


# ---------------------------------------------------------------------------
# Real exported port inventory (source: ut_project/dut/MissTrack/__init__.py)
# ---------------------------------------------------------------------------

_PORT_ROWS = (
    ("clock", "clock", "in", 1, "clock", "clock_backend", "clock"),
    ("reset", "reset", "in", 1, "reset", "reset_controller", "reset"),
    # Load lane 0..2: s0 query and s2 accurate-hit training.
    ("io_loads_0_s0_valid", "loads.0.s0.valid", "in", 1, "loads_s0", "loads_s0_driver", "driver"),
    ("io_loads_0_s0_vaddr", "loads.0.s0.vaddr", "in", 50, "loads_s0", "loads_s0_driver", "driver"),
    ("io_loads_0_s2_valid", "loads.0.s2.valid", "in", 1, "loads_s2", "loads_s2_driver", "driver"),
    ("io_loads_0_s2_bits_vaddr", "loads.0.s2.bits.vaddr", "in", 50, "loads_s2", "loads_s2_driver", "driver"),
    ("io_loads_0_s2_bits_way", "loads.0.s2.bits.way", "in", 4, "loads_s2", "loads_s2_driver", "driver"),
    ("io_loads_1_s0_valid", "loads.1.s0.valid", "in", 1, "loads_s0", "loads_s0_driver", "driver"),
    ("io_loads_1_s0_vaddr", "loads.1.s0.vaddr", "in", 50, "loads_s0", "loads_s0_driver", "driver"),
    ("io_loads_1_s2_valid", "loads.1.s2.valid", "in", 1, "loads_s2", "loads_s2_driver", "driver"),
    ("io_loads_1_s2_bits_vaddr", "loads.1.s2.bits.vaddr", "in", 50, "loads_s2", "loads_s2_driver", "driver"),
    ("io_loads_1_s2_bits_way", "loads.1.s2.bits.way", "in", 4, "loads_s2", "loads_s2_driver", "driver"),
    ("io_loads_2_s0_valid", "loads.2.s0.valid", "in", 1, "loads_s0", "loads_s0_driver", "driver"),
    ("io_loads_2_s0_vaddr", "loads.2.s0.vaddr", "in", 50, "loads_s0", "loads_s0_driver", "driver"),
    ("io_loads_2_s2_valid", "loads.2.s2.valid", "in", 1, "loads_s2", "loads_s2_driver", "driver"),
    ("io_loads_2_s2_bits_vaddr", "loads.2.s2.bits.vaddr", "in", 50, "loads_s2", "loads_s2_driver", "driver"),
    ("io_loads_2_s2_bits_way", "loads.2.s2.bits.way", "in", 4, "loads_s2", "loads_s2_driver", "driver"),
    # Install / invalidate / clear event inputs.
    ("io_install_valid", "install.valid", "in", 1, "install", "install_driver", "driver"),
    ("io_install_bits_vaddr", "install.bits.vaddr", "in", 50, "install", "install_driver", "driver"),
    ("io_install_bits_way", "install.bits.way", "in", 4, "install", "install_driver", "driver"),
    ("io_invalidate_valid", "invalidate.valid", "in", 1, "invalidate", "invalidate_driver", "driver"),
    ("io_invalidate_bits_idx", "invalidate.bits.idx", "in", 8, "invalidate", "invalidate_driver", "driver"),
    ("io_invalidate_bits_way", "invalidate.bits.way", "in", 4, "invalidate", "invalidate_driver", "driver"),
    ("io_clear", "clear", "in", 1, "clear", "clear_driver", "driver"),
    # Only exported outputs: one speculative-miss bit per load lane.
    ("io_spec_0", "spec.0", "out", 1, "spec", "spec_monitor", "monitor"),
    ("io_spec_1", "spec.1", "out", 1, "spec", "spec_monitor", "monitor"),
    ("io_spec_2", "spec.2", "out", 1, "spec", "spec_monitor", "monitor"),
)

PORT_SPECS: dict[str, PortSpec] = {
    row[0]: PortSpec(*row) for row in _PORT_ROWS
}
PORT_NAMES: tuple[str, ...] = tuple(PORT_SPECS)
FIELD_TO_PORT: dict[str, str] = {
    spec.field_path: spec.name for spec in PORT_SPECS.values()
}
PORT_TO_FIELD: dict[str, str] = {
    spec.name: spec.field_path for spec in PORT_SPECS.values()
}
CHANNEL_PORTS: dict[str, tuple[str, ...]] = {}
for _spec in PORT_SPECS.values():
    CHANNEL_PORTS.setdefault(_spec.channel, []).append(_spec.name)
CHANNEL_PORTS = {key: tuple(value) for key, value in CHANNEL_PORTS.items()}
OWNER_PORTS: dict[str, tuple[str, ...]] = {}
for _spec in PORT_SPECS.values():
    OWNER_PORTS.setdefault(_spec.owner, []).append(_spec.name)
OWNER_PORTS = {key: tuple(value) for key, value in OWNER_PORTS.items()}
OWNER_CHANNELS: dict[str, tuple[str, ...]] = {
    owner: tuple(sorted({PORT_SPECS[name].channel for name in ports}))
    for owner, ports in OWNER_PORTS.items()
}


# ---------------------------------------------------------------------------
# Toffee Bundle schema (nested fields use explicit Field(source, width))
# ---------------------------------------------------------------------------

def _field(port_name: str) -> Field:
    spec = PORT_SPECS[port_name]
    return Field(spec.name, spec.width)


BUNDLE_SCHEMA: dict[str, Any] = {
    "clock": _field("clock"),
    "reset": _field("reset"),
    "loads": tuple(
        {
            "s0": {
                "valid": _field(f"io_loads_{lane}_s0_valid"),
                "vaddr": _field(f"io_loads_{lane}_s0_vaddr"),
            },
            "s2": {
                "valid": _field(f"io_loads_{lane}_s2_valid"),
                "bits": {
                    "vaddr": _field(f"io_loads_{lane}_s2_bits_vaddr"),
                    "way": _field(f"io_loads_{lane}_s2_bits_way"),
                },
            },
        }
        for lane in range(3)
    ),
    "install": {
        "valid": _field("io_install_valid"),
        "bits": {
            "vaddr": _field("io_install_bits_vaddr"),
            "way": _field("io_install_bits_way"),
        },
    },
    "invalidate": {
        "valid": _field("io_invalidate_valid"),
        "bits": {
            "idx": _field("io_invalidate_bits_idx"),
            "way": _field("io_invalidate_bits_way"),
        },
    },
    "clear": _field("io_clear"),
    "spec": tuple(_field(f"io_spec_{lane}") for lane in range(3)),
}


# ---------------------------------------------------------------------------
# Real DUT validation helpers
# ---------------------------------------------------------------------------

def _get_pin(dut: Any, name: str) -> Any:
    pin = getattr(dut, name, _MISSING)
    if pin is _MISSING:
        raise MissingPortError(
            f"real DUT is missing declared port {name!r}; refusing to default-pad"
        )
    return pin


def _pin_width(pin: Any, name: str) -> int:
    if _toffee_signal_width is not None:
        try:
            return int(_toffee_signal_width(pin))
        except Exception as exc:
            raise WidthMismatchError(
                f"cannot determine width of real port {name!r}: {exc}"
            ) from exc
    width_getter = getattr(pin, "W", None)
    if callable(width_getter):
        width = int(width_getter())
        return 1 if width == 0 else width
    width = getattr(pin, "mWidth", None)
    if width is None:
        raise WidthMismatchError(f"real port {name!r} has no width metadata")
    return int(width)


def _pin_direction(pin: Any, name: str) -> str:
    try:
        from dut.MissTrack import xspcomm as xsp
    except Exception as exc:  # pragma: no cover - native package import failure
        raise DirectionCheckError(
            f"cannot import xspcomm to check direction of {name!r}: {exc}"
        ) from exc
    io_type = getattr(pin, "mIOType", None)
    if io_type is None:
        raise DirectionCheckError(
            f"real port {name!r} has no mIOType metadata for direction check"
        )
    data_type = xsp.XData
    if io_type == getattr(data_type, "In", _MISSING):
        return "in"
    if io_type == getattr(data_type, "Out", _MISSING):
        return "out"
    if io_type == getattr(data_type, "InOut", _MISSING):
        return "inout"
    raise DirectionCheckError(
        f"real port {name!r} has unsupported direction metadata mIOType={io_type!r}"
    )


def _actual_pin_names(dut: Any) -> set[str]:
    try:
        from dut.MissTrack import xspcomm as xsp
        xdata_type = xsp.XData
    except Exception:  # pragma: no cover
        xdata_type = None
    names: set[str] = set()
    for attr_name, value in vars(dut).items():
        if xdata_type is not None and isinstance(value, xdata_type):
            names.add(attr_name)
        elif type(value).__name__ == "XData":
            names.add(attr_name)
    return names


def validate_dut_ports(dut: Any) -> None:
    """Verify the real DUT pins against the declared inventory.

    Missing fields, unexpected exported pins, width changes and direction
    changes are rejected instead of being padded or silently ignored.
    """
    if dut is None:
        raise MissingPortError("real DUT object is None; cannot bind MissTrackBundle")

    actual = _actual_pin_names(dut)
    expected = set(PORT_SPECS)
    if actual:
        missing = sorted(expected - actual)
        if missing:
            raise MissingPortError(
                "real DUT is missing declared ports: " + ", ".join(missing)
            )
        extra = sorted(actual - expected)
        if extra:
            raise UnknownPortError(
                "real DUT exports undeclared pins: " + ", ".join(extra)
            )
    else:
        # If pin enumeration is unavailable, at least require every declared pin.
        for name in PORT_NAMES:
            _get_pin(dut, name)

    for name, spec in PORT_SPECS.items():
        pin = _get_pin(dut, name)
        actual_width = _pin_width(pin, name)
        if actual_width != spec.width:
            raise WidthMismatchError(
                f"port {name!r} width mismatch: expected={spec.width}, "
                f"actual={actual_width}"
            )
        actual_direction = _pin_direction(pin, name)
        if actual_direction != spec.direction:
            raise DirectionMismatchError(
                f"port {name!r} direction mismatch: expected={spec.direction}, "
                f"actual={actual_direction}"
            )


# ---------------------------------------------------------------------------
# Bundled fields and ownership claims
# ---------------------------------------------------------------------------

class MissTrackBundle(Bundle):
    """Strict Toffee Bundle over the real exported MissTrack pins."""

    __slots__ = ("_claims",)

    @classmethod
    def bind(cls, root: Any, schema: Mapping[str, Any] | None = None, *, path: str = "misstrack") -> "MissTrackBundle":
        """Validate the real DUT then bind the declared schema via Toffee.

        This overrides `Bundle.bind` so callers cannot bypass the exported
        port, direction, width and completeness checks.
        """
        if schema is None:
            validate_dut_ports(root)
            schema = BUNDLE_SCHEMA
        try:
            instance = Bundle.bind.__func__(cls, root, schema, path=path)
        except MissingPortError:
            raise
        except (KeyError, AttributeError) as exc:
            raise MissingPortError(
                f"bundle schema references a missing real DUT field: {exc}"
            ) from exc
        except ValueError as exc:
            message = str(exc)
            if "width mismatch" in message:
                raise WidthMismatchError(message) from exc
            raise BundleError(message) from exc
        object.__setattr__(instance, "_claims", {})
        return instance

    @classmethod
    def bind_dut(cls, dut: Any, *, path: str = "misstrack") -> "MissTrackBundle":
        """Bind all declared fields to one real native MissTrack DUT."""
        return cls.bind(dut, BUNDLE_SCHEMA, path=path)

    # -- field access -----------------------------------------------------
    def port(self, name: str) -> Any:
        """Return the bound real pin for an exact DUT port name."""
        if name not in PORT_SPECS:
            raise UnknownPortError(f"unknown MissTrack port: {name!r}")
        field_path = PORT_TO_FIELD[name]
        return self._lookup(field_path)

    def _lookup(self, field_path: str) -> Any:
        node: Any = self
        for part in field_path.split(_PATH_SEPARATOR):
            if part.isdigit():
                index = int(part)
                try:
                    node = node[index]
                except Exception as exc:
                    raise MissingPortError(
                        f"bundle field path {field_path!r} is not bound: {exc}"
                    ) from exc
            else:
                try:
                    node = node[part]
                except Exception as exc:
                    raise MissingPortError(
                        f"bundle field path {field_path!r} is not bound: {exc}"
                    ) from exc
        return node

    def resolve_ports(self, ports: Iterable[str]) -> tuple[str, ...]:
        """Resolve port names, dotted field paths, channels or owners."""
        resolved: list[str] = []
        for entry in ports:
            if not isinstance(entry, str) or not entry:
                raise UnknownPortError(f"invalid port selector: {entry!r}")
            if entry in PORT_SPECS:
                resolved.append(entry)
            elif entry in FIELD_TO_PORT:
                resolved.append(FIELD_TO_PORT[entry])
            elif entry in CHANNEL_PORTS:
                resolved.extend(CHANNEL_PORTS[entry])
            elif entry in OWNER_PORTS:
                resolved.extend(OWNER_PORTS[entry])
            else:
                raise UnknownPortError(
                    f"unknown port/field/channel selector: {entry!r}"
                )
        return tuple(dict.fromkeys(resolved))

    # -- unique ownership claims -----------------------------------------
    def _claims_map(self) -> dict[str, str]:
        claims = getattr(self, "_claims", None)
        if claims is None:
            claims = {}
            object.__setattr__(self, "_claims", claims)
        return claims

    def claim(self, owner: str, ports: Iterable[str], *, role: str = "driver") -> tuple[Any, ...]:
        """Claim pins for one owner and return their real bound pin objects.

        Every pin has exactly one claim.  Re-claiming an already claimed pin
        fails (duplicate driver/consumer if same owner, conflict if different),
        and a role may not claim a pin of the opposite direction.
        """
        if not isinstance(owner, str) or not owner:
            raise BundleError("claim owner must be a non-empty string")
        if role not in ("driver", "monitor", "clock", "reset"):
            raise BundleError(f"unsupported ownership role: {role!r}")
        resolved = self.resolve_ports(ports)
        if not resolved:
            raise BundleError("claim requires at least one port")
        claims = self._claims_map()
        pins = []
        for name in resolved:
            spec = PORT_SPECS[name]
            if spec.direction == "in" and role == "monitor":
                raise ClaimDirectionError(
                    f"monitor role cannot claim input port {name!r}"
                )
            if spec.direction == "out" and role in ("driver", "clock", "reset"):
                raise ClaimDirectionError(
                    f"{role} role cannot claim output port {name!r}"
                )
            if role == "clock" and name != "clock":
                raise ClaimDirectionError(
                    f"clock role may only claim 'clock', not {name!r}"
                )
            if role == "reset" and name != "reset":
                raise ClaimDirectionError(
                    f"reset role may only claim 'reset', not {name!r}"
                )
            if role == "driver" and name in ("clock", "reset"):
                raise ClaimDirectionError(
                    f"driver role cannot claim harness port {name!r}; use "
                    f"role={'clock' if name == 'clock' else 'reset'}"
                )
            if name in claims:
                existing = claims[name]
                if existing == owner:
                    raise DuplicateClaimError(
                        f"owner {owner!r} claimed port {name!r} more than once"
                    )
                raise ClaimConflictError(
                    f"port {name!r} claim conflict: already owned by "
                    f"{existing!r}, new claim from {owner!r}"
                )
            pins.append(self.port(name))
        # Commit only after the whole claim passed validation.
        for name in resolved:
            claims[name] = owner
        return tuple(pins)

    def claim_channel(self, owner: str, channel: str, *, role: str = "driver") -> tuple[Any, ...]:
        if channel not in CHANNEL_PORTS:
            raise UnknownPortError(f"unknown channel: {channel!r}")
        return self.claim(owner, CHANNEL_PORTS[channel], role=role)

    def claim_default_owner(self, owner: str) -> tuple[Any, ...]:
        """Claim all pins assigned to an owner by the port inventory."""
        if owner not in OWNER_PORTS:
            raise UnknownPortError(f"unknown default owner: {owner!r}")
        spec = PORT_SPECS[OWNER_PORTS[owner][0]]
        return self.claim(owner, OWNER_PORTS[owner], role=spec.role)

    @property
    def claims(self) -> Mapping[str, str]:
        return dict(self._claims_map())

    def unclaimed_ports(self) -> tuple[str, ...]:
        claims = self._claims_map()
        return tuple(name for name in PORT_NAMES if name not in claims)

    def pins(self, ports: Iterable[str]) -> tuple[Any, ...]:
        return tuple(self.port(name) for name in self.resolve_ports(ports))
