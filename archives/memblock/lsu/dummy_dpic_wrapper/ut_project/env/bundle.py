"""Bound port bundle for DummyDPICWrapper_LrScEvent.

The DUT exposes only six input ports and no output ports:

    clock, reset, io_valid, io_bits_valid, io_bits_success, io_bits_coreid[7:0]

This module binds those physical ports through a Toffee ``Bundle`` with
explicit direction, width and single-owner metadata. Missing/extra fields,
width mismatches, wrong directions and duplicate physical claims raise errors;
nothing is silently defaulted to zero or expanded beyond the exported ports.
"""

from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType
from typing import Iterable, Mapping

from toffee import Bundle, Field
from toffee.signals import signal_identity, signal_width

__all__ = [
    "BundleBindingError",
    "BundleDirectionError",
    "BundlePortError",
    "BundleWidthError",
    "OWNER_GROUPS",
    "PORT_SPECS",
    "PORT_SPECS_BY_NAME",
    "PortClaimError",
    "PortOwnership",
    "PortSpec",
    "actual_dut_ports",
    "bind_dut_ports",
    "build_bundle_schema",
    "validate_bound_bundle",
]


class BundlePortError(ValueError):
    """Raised when the real DUT ports cannot be bound without ambiguity."""


class BundleBindingError(BundlePortError):
    """Raised when a required port is missing or an extra port is unmapped."""


class BundleDirectionError(BundlePortError):
    """Raised when a bound signal direction disagrees with the port contract."""


class BundleWidthError(BundlePortError):
    """Raised when a bound signal width disagrees with the port contract."""


class PortClaimError(BundlePortError):
    """Raised when two logical owners claim the same port or physical signal."""


@dataclass(frozen=True)
class PortSpec:
    """Contract for one actually exported DUT port."""

    name: str
    direction: str
    width: int
    owner: str


# Derived from ut_project/dut/DummyDPICWrapper_LrScEvent/__init__.py and
# docs/spec/design/DummyDPICWrapper_LrScEvent.md#L39-L47. Scalar XData ports
# report W()==0 in the generated wrapper; signal_width() normalises that to 1.
PORT_SPECS: tuple[PortSpec, ...] = (
    PortSpec("clock", "input", 1, "execution.clock"),
    PortSpec("reset", "input", 1, "env.reset"),
    PortSpec("io_valid", "input", 1, "env.lrsc_transaction_driver"),
    PortSpec("io_bits_valid", "input", 1, "env.lrsc_transaction_driver"),
    PortSpec("io_bits_success", "input", 1, "env.lrsc_transaction_driver"),
    PortSpec("io_bits_coreid", "input", 8, "env.lrsc_transaction_driver"),
)
"""All real exported ports of DummyDPICWrapper_LrScEvent, in channel order."""

OWNER_GROUPS: Mapping[str, tuple[str, ...]] = MappingProxyType(
    {
        "execution.clock": ("clock",),
        "env.reset": ("reset",),
        "env.lrsc_transaction_driver": (
            "io_valid",
            "io_bits_valid",
            "io_bits_success",
            "io_bits_coreid",
        ),
    }
)
"""Single-owner partition: every port belongs to exactly one driver/owner."""

PORT_SPECS_BY_NAME: Mapping[str, PortSpec] = MappingProxyType(
    {spec.name: spec for spec in PORT_SPECS}
)


def _validate_specs(
    specs: tuple[PortSpec, ...] | list[PortSpec] = PORT_SPECS,
    owner_groups: Mapping[str, Iterable[str]] | None = OWNER_GROUPS,
) -> None:
    names = [spec.name for spec in specs]
    if len(set(names)) != len(names):
        duplicates = sorted({name for name in names if names.count(name) > 1})
        raise BundleBindingError(f"duplicate port specification(s): {duplicates}")
    if not names:
        raise BundleBindingError("port specification cannot be empty")
    for spec in specs:
        if spec.direction not in ("input", "output", "inout"):
            raise BundleBindingError(
                f"{spec.name}: invalid direction {spec.direction!r}"
            )
        if spec.width <= 0:
            raise BundleBindingError(
                f"{spec.name}: width must be positive, got {spec.width}"
            )
        if not spec.owner:
            raise BundleBindingError(f"{spec.name}: owner must be non-empty")

    if owner_groups is None:
        return
    seen: dict[str, str] = {}
    for owner, fields in owner_groups.items():
        if not owner:
            raise PortClaimError("owner group name must be non-empty")
        for name in fields:
            if name not in PORT_SPECS_BY_NAME:
                raise PortClaimError(
                    f"{owner} claims unknown DUT port {name!r}"
                )
            previous = seen.get(name)
            if previous is not None:
                raise PortClaimError(
                    f"DUT port {name!r} has more than one declared owner: "
                    f"{previous} and {owner}"
                )
            seen[name] = owner
    missing = sorted(set(names) - set(seen))
    if missing:
        raise PortClaimError(f"DUT port(s) missing a declared owner: {missing}")
    for spec in specs:
        declared = seen[spec.name]
        if declared != spec.owner:
            raise PortClaimError(
                f"{spec.name}: PORT_SPECS owner {spec.owner!r} disagrees with "
                f"OWNER_GROUPS owner {declared!r}"
            )


def build_bundle_schema(
    specs: tuple[PortSpec, ...] | list[PortSpec] = PORT_SPECS,
) -> dict[str, Field]:
    """Return the field mapping used by Bundle.bind.

    Every field names the real DUT port and states its expected width, so
    Toffee rejects width mismatches instead of truncating or padding values.
    """

    _validate_specs(specs)
    return {spec.name: Field(spec.name, spec.width) for spec in specs}


def actual_dut_ports(dut: object) -> tuple[str, ...]:
    """Return the actual exported port names from the generated DUT wrapper."""

    get_xport = getattr(dut, "GetXPort", None)
    if not callable(get_xport):
        raise BundleBindingError("DUT does not expose GetXPort(); cannot list ports")
    xport = get_xport()
    get_keys = getattr(xport, "GetKeys", None)
    if not callable(get_keys):
        raise BundleBindingError("DUT xport does not expose GetKeys()")
    keys = tuple(str(key) for key in get_keys())
    if not keys:
        raise BundleBindingError("DUT xport reported no exported ports")
    return keys


def _check_direction(spec: PortSpec, signal: object) -> None:
    is_out = getattr(signal, "IsOutIO", None)
    is_in = getattr(signal, "IsInIO", None)
    if not callable(is_in) and not callable(is_out):
        raise BundleDirectionError(
            f"{spec.name}: bound signal has no direction metadata"
        )
    if spec.direction == "input":
        if callable(is_out) and bool(is_out()):
            raise BundleDirectionError(
                f"{spec.name}: expected input port but bound signal is an output"
            )
        if callable(is_in) and not bool(is_in()):
            raise BundleDirectionError(
                f"{spec.name}: expected input port but bound signal is not an input"
            )
    elif spec.direction == "output":
        if callable(is_out) and not bool(is_out()):
            raise BundleDirectionError(
                f"{spec.name}: expected output port but bound signal is not an output"
            )
        if callable(is_in) and bool(is_in()):
            raise BundleDirectionError(
                f"{spec.name}: expected output port but bound signal is an input"
            )


def validate_bound_bundle(
    bundle: Bundle,
    specs: tuple[PortSpec, ...] | list[PortSpec] = PORT_SPECS,
) -> Bundle:
    """Validate field membership, direction, width and physical uniqueness."""

    _validate_specs(specs)
    expected = {spec.name: spec for spec in specs}
    present = tuple(bundle.keys())
    missing = sorted(set(expected) - set(present))
    extra = sorted(set(present) - set(expected))
    if missing or extra:
        raise BundleBindingError(
            f"bundle shape mismatch: missing={missing}, extra={extra}"
        )
    if len(present) != len(set(present)):
        raise BundleBindingError("bundle contains duplicate field names")

    identities: dict[tuple[str, int], str] = {}
    for name in present:
        node = bundle[name]
        if isinstance(node, Bundle):
            raise BundleBindingError(
                f"{name}: expected a scalar physical port, got nested Bundle"
            )
        spec = expected[name]
        width = signal_width(node)
        if width != spec.width:
            raise BundleWidthError(
                f"{name}: width mismatch: expected={spec.width}, actual={width}"
            )
        _check_direction(spec, node)
        identity = signal_identity(node)
        previous = identities.get(identity)
        if previous is not None:
            raise PortClaimError(
                f"physical signal for {name!r} is already bound by {previous!r}"
            )
        identities[identity] = name
    return bundle


def bind_dut_ports(dut: object, *, path: str = "lrscevent") -> Bundle:
    """Bind every real DUT port through one Toffee Bundle.

    The exported port list must match the schema exactly. A missing DUT port,
    an unbound DUT port, wrong width/direction or aliased physical signal raises
    instead of filling defaults or enlarging the exported interface.
    """

    _validate_specs()
    actual = set(actual_dut_ports(dut))
    expected = set(PORT_SPECS_BY_NAME)
    unmapped = sorted(actual - expected)
    if unmapped:
        raise BundleBindingError(
            f"unmapped actual DUT port(s): {unmapped}; add them to the port contract "
            "instead of silently ignoring them"
        )
    missing = sorted(expected - actual)
    if missing:
        raise BundleBindingError(
            f"DUT is missing required port(s): {missing}; refusing to fill defaults"
        )
    try:
        bundle = Bundle.bind(dut, build_bundle_schema(), path=path)
    except FileNotFoundError:
        raise
    except (AttributeError, KeyError, TypeError, ValueError) as exc:
        raise BundleBindingError(f"cannot bind DUT ports: {exc}") from exc
    return validate_bound_bundle(bundle)


class PortOwnership:
    """Single-owner claim ledger for logical drivers over one bound bundle.

    Claims are atomic: a conflicting claim leaves earlier claims unchanged.
    A different owner claiming the same field or the same physical signal
    raises PortClaimError; re-claiming by the same owner is idempotent, as
    in Toffee's Execution driver registry.
    """

    def __init__(
        self,
        specs: tuple[PortSpec, ...] | list[PortSpec] = PORT_SPECS,
        owner_groups: Mapping[str, Iterable[str]] | None = OWNER_GROUPS,
    ) -> None:
        _validate_specs(specs, owner_groups)
        self._specs = {spec.name: spec for spec in specs}
        self._field_owner: dict[str, str] = {}
        self._identity_owner: dict[tuple[str, int], tuple[str, str]] = {}

    def claim(
        self,
        owner: str,
        fields: Iterable[str],
        *,
        bundle: Bundle | None = None,
    ) -> tuple[str, ...]:
        if not owner:
            raise PortClaimError("claim requires a non-empty owner")
        claimed = tuple(fields)
        if not claimed:
            raise PortClaimError(f"{owner}: claim requires at least one field")
        if len(set(claimed)) != len(claimed):
            raise PortClaimError(f"{owner}: duplicate field in one claim")
        unknown = [name for name in claimed if name not in self._specs]
        if unknown:
            raise PortClaimError(f"{owner}: unknown DUT port(s) {unknown}")

        conflicts = {
            name: self._field_owner[name]
            for name in claimed
            if name in self._field_owner and self._field_owner[name] != owner
        }
        if conflicts:
            raise PortClaimError(
                f"{owner}: port claim conflict: "
                + ", ".join(
                    f"{name} already owned by {other}"
                    for name, other in sorted(conflicts.items())
                )
            )

        new_identities: dict[tuple[str, int], tuple[str, str]] = {}
        if bundle is not None:
            for name in claimed:
                identity = signal_identity(bundle[name])
                previous = self._identity_owner.get(identity)
                if previous is not None and previous[0] != owner:
                    raise PortClaimError(
                        f"{owner}: physical signal for {name!r} already claimed "
                        f"by {previous[0]} as {previous[1]!r}"
                    )
                prior_new = new_identities.get(identity)
                if prior_new is not None and prior_new[0] != owner:
                    raise PortClaimError(
                        f"{owner}: physical signal for {name!r} aliases {prior_new[1]!r}"
                    )
                new_identities[identity] = (owner, name)

        for name in claimed:
            self._field_owner[name] = owner
        for identity, entry in new_identities.items():
            self._identity_owner[identity] = entry
        return claimed

    def owner_of(self, field_name: str) -> str | None:
        return self._field_owner.get(field_name)

    def owners(self) -> Mapping[str, str]:
        return MappingProxyType(dict(self._field_owner))

    def unclaimed(self) -> tuple[str, ...]:
        return tuple(
            name for name in self._specs if name not in self._field_owner
        )

    def claim_declared_owners(self, bundle: Bundle) -> Mapping[str, str]:
        """Apply the declared unique-owner partition to a bound bundle."""

        for owner, fields in OWNER_GROUPS.items():
            self.claim(owner, fields, bundle=bundle)
        return self.owners()
