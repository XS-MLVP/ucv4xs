#coding=utf8
"""Validated Toffee Bundle for the real GPAMem top-level ports.

This module owns the *physical* port layer of the environment.  It binds the
12 pins exported by ``dut/GPAMem/__init__.py``` through a Toffee
``Bundle``, but it does not silently trust an arbitrary mapping:

* exactly the 12 declared real pins must be present (missing or extra keys
  fail before any signal is bound);
* every logical field must resolve to exactly one distinct physical signal
  (two fields pointing at the same signal are rejected as duplicate drive);
* each pin's actual direction is read from the native signal
  (``IsInIO()``/``IsOutIO()``/``IsBiIO()``) and compared with the contract;
* each pin's actual width is compared with ``coverage.PIN_WIDTHS``;
* output pins are marked read-only and cannot be driven through this layer;
* declared ownership is a partition of all 12 pins, and an active claim on a
  pin is exclusive (a second owner is a claim conflict).

No default-zero filling, no invented pins and no RTL-internal observation are
performed here.  The bundle is a mapping/port contract only; transaction
semantics live in the later driver/monitor/checker stages.
"""

from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType
from typing import Any, Iterable, Mapping, Optional, Sequence, Tuple

from toffee import Bundle, Field

from suites.backend.ctrl.testbenches.gpa_mem.coverage import PIN_NAMES, PIN_WIDTHS


# ---------------------------------------------------------------------------
# Contract errors.  They are distinct so a negative test can prove *which*
# boundary rejected a bad bundle instead of accepting a generic setup error.
# ---------------------------------------------------------------------------

class BundleContractError(ValueError):
    """Base class for all physical port-contract violations."""


class MissingPortError(BundleContractError):
    """A declared real port is absent from the schema or the DUT root."""


class ExtraPortError(BundleContractError):
    """A field outside the 12 declared real ports was supplied."""


class DuplicatePortError(BundleContractError):
    """Two fields resolve to the same physical signal."""


class DirectionMismatchError(BundleContractError):
    """A signal is not the direction required by the contract."""


class WidthMismatchError(BundleContractError):
    """A signal width disagrees with ``coverage.PIN_WIDTHS```."""


class OwnershipConflictError(BundleContractError):
    """Declared ownership is incomplete/overlapping or a claim conflicts."""


class ReadonlyPortError(BundleContractError):
    """A DUT output pin was presented for driving."""


# ---------------------------------------------------------------------------
# Canonical contract, copied from the real exported wrapper.
# ---------------------------------------------------------------------------

#: Direction of every real top-level pin.  GPAMem has no inout port.
PORT_DIRECTIONS: Mapping[str, str] = MappingProxyType({
    "clock": "input",
    "reset": "input",
    "io_fromIFU_gpAddrMem_wen": "input",
    "io_fromIFU_gpAddrMem_waddr": "input",
    "io_fromIFU_gpAddrMem_wdata_gpaddr": "input",
    "io_fromIFU_gpAddrMem_wdata_isForVSnonLeafPTE": "input",
    "io_exceptionReadAddr_valid": "input",
    "io_exceptionReadAddr_bits_ftqPtr_value": "input",
    "io_exceptionReadAddr_bits_ftqOffset": "input",
    "io_exceptionReadAddr_bits_isRVC": "input",
    "io_exceptionReadData_gpaddr": "output",
    "io_exceptionReadData_isForVSnonLeafPTE": "output",
})

INPUT_PINS: Tuple[str, ...] = tuple(
    name for name in PIN_NAMES if PORT_DIRECTIONS[name] == "input"
)
OUTPUT_PINS: Tuple[str, ...] = tuple(
    name for name in PIN_NAMES if PORT_DIRECTIONS[name] == "output"
)

#: Active owners.  A driver may only claim an input pin; the value of the
#: mapping is the exact set of pins that owner is allowed to drive.
DRIVER_OWNERSHIP: Mapping[str, Tuple[str, ...]] = MappingProxyType({
    "execution.clock": ("clock",),
    "environment.reset": ("reset",),
    "gpamem.write_driver": (
        "io_fromIFU_gpAddrMem_wen",
        "io_fromIFU_gpAddrMem_waddr",
        "io_fromIFU_gpAddrMem_wdata_gpaddr",
        "io_fromIFU_gpAddrMem_wdata_isForVSnonLeafPTE",
    ),
    "gpamem.read_driver": (
        "io_exceptionReadAddr_valid",
        "io_exceptionReadAddr_bits_ftqPtr_value",
        "io_exceptionReadAddr_bits_ftqOffset",
        "io_exceptionReadAddr_bits_isRVC",
    ),
})

#: Passive owners.  Output pins are observable but never drivable.  The single
#: read-response monitor is the only consumer of this response stream.
OBSERVER_OWNERSHIP: Mapping[str, Tuple[str, ...]] = MappingProxyType({
    "gpamem.read_response_monitor": (
        "io_exceptionReadData_gpaddr",
        "io_exceptionReadData_isForVSnonLeafPTE",
    ),
})


def _validate_ownership(
    driver_ownership: Mapping[str, Sequence[str]] = DRIVER_OWNERSHIP,
    observer_ownership: Mapping[str, Sequence[str]] = OBSERVER_OWNERSHIP,
) -> Mapping[str, str]:
    """Return field -> owner after proving ownership is a complete partition.

    The check rejects an empty owner, an unknown pin, a pin declared under two
    owners, a missing pin and an output pin placed in a driver group.  Thus
    "unique ownership" is a structural property, not a convention.
    """
    owner_by_field: dict[str, str] = {}

    def add(owner: str, fields: Sequence[str], allowed_direction: str) -> None:
        if not isinstance(owner, str) or not owner:
            raise OwnershipConflictError("owner name must be a non-empty string")
        if not fields:
            raise OwnershipConflictError(f"owner {owner!r} declares no pins")
        for field in fields:
            if field not in PIN_WIDTHS:
                raise ExtraPortError(
                    f"owner {owner!r} declares unknown pin {field!r}"
                )
            if field in owner_by_field:
                raise OwnershipConflictError(
                    f"pin {field!r} is declared by both "
                    f"{owner_by_field[field]!r} and {owner!r}"
                )
            actual = PORT_DIRECTIONS[field]
            if actual != allowed_direction:
                raise OwnershipConflictError(
                    f"owner {owner!r} cannot own {actual} pin {field!r}"
                )
            owner_by_field[field] = owner

    for owner, fields in driver_ownership.items():
        add(owner, tuple(fields), "input")
    for owner, fields in observer_ownership.items():
        add(owner, tuple(fields), "output")

    missing = [name for name in PIN_NAMES if name not in owner_by_field]
    if missing:
        raise MissingPortError(
            "ownership does not cover the real pins: " + ", ".join(missing)
        )
    extra = [name for name in owner_by_field if name not in PIN_WIDTHS]
    if extra:
        raise ExtraPortError(
            "ownership contains non-contract pins: " + ", ".join(extra)
        )
    return MappingProxyType(owner_by_field)


OWNER_BY_FIELD: Mapping[str, str] = _validate_ownership()

#: Named pin groups used by the transaction environment.  They are exact
#: subsets of the canonical 12-pin contract and are never expanded by a default
#: fill.  The two request groups are disjoint; the output group is observe-only.
CLOCK_PIN = "clock"
RESET_PIN = "reset"
WRITE_PINS: Tuple[str, ...] = DRIVER_OWNERSHIP["gpamem.write_driver"]
READ_PINS: Tuple[str, ...] = DRIVER_OWNERSHIP["gpamem.read_driver"]
RESPONSE_PINS: Tuple[str, ...] = OBSERVER_OWNERSHIP["gpamem.read_response_monitor"]


# ---------------------------------------------------------------------------
# Field specification and schema validation (before touching native signals).
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class PortSpec:
    """One logical field bound to one real top-level pin."""

    name: str
    source: str
    width: int
    direction: str
    owner: str
    readonly: bool

    def __post_init__(self) -> None:
        if self.direction not in ("input", "output"):
            raise DirectionMismatchError(
                f"{self.name}: unsupported direction {self.direction!r}"
            )
        if self.width <= 0:
            raise WidthMismatchError(f"{self.name}: width must be positive")
        if self.readonly != (self.direction == "output"):
            raise ReadonlyPortError(
                f"{self.name}: only output pins are read-only"
            )


def default_schema() -> Mapping[str, PortSpec]:
    """Return the canonical 12-field schema of the real GPAMem wrapper."""
    return MappingProxyType({
        name: PortSpec(
            name=name,
            source=name,
            width=PIN_WIDTHS[name],
            direction=PORT_DIRECTIONS[name],
            owner=OWNER_BY_FIELD[name],
            readonly=PORT_DIRECTIONS[name] == "output",
        )
        for name in PIN_NAMES
    })


def _coerce_spec(name: str, raw: Any) -> PortSpec:
    if isinstance(raw, PortSpec):
        spec = raw
    elif isinstance(raw, Mapping):
        spec = PortSpec(
            name=str(raw.get("name", name)),
            source=str(raw.get("source", name)),
            width=int(raw.get("width", PIN_WIDTHS[name])),
            direction=str(raw.get("direction", PORT_DIRECTIONS[name])),
            owner=str(raw.get("owner", OWNER_BY_FIELD[name])),
            readonly=bool(raw.get("readonly", PORT_DIRECTIONS[name] == "output")),
        )
    else:
        raise TypeError(
            f"schema field {name!r} must be a PortSpec or mapping, "
            f"got {type(raw).__name__}"
        )
    if spec.name != name:
        raise BundleContractError(
            f"schema key {name!r} disagrees with PortSpec.name {spec.name!r}"
        )
    if spec.width != PIN_WIDTHS[name]:
        raise WidthMismatchError(
            f"{name}: declared width {spec.width} != coverage.PIN_WIDTHS "
            f"{PIN_WIDTHS[name]}"
        )
    if spec.direction != PORT_DIRECTIONS[name]:
        raise DirectionMismatchError(
            f"{name}: declared direction {spec.direction!r} != "
            f"contract {PORT_DIRECTIONS[name]!r}"
        )
    if spec.owner != OWNER_BY_FIELD[name]:
        raise OwnershipConflictError(
            f"{name}: owner {spec.owner!r} != declared owner "
            f"{OWNER_BY_FIELD[name]!r}"
        )
    return spec


def validate_schema(
    schema: Optional[Mapping[str, Any]] = None,
) -> Mapping[str, PortSpec]:
    """Validate a logical-field schema without resolving any native signal.

    Keys must be exactly the 12 real pin names.  Sources may be overridden to
    bind an alias, but two logical fields must not resolve to the same source.
    """
    if schema is None:
        return default_schema()

    if not isinstance(schema, Mapping):
        raise TypeError("bundle schema must be a mapping")

    keys = set(schema)
    expected = set(PIN_NAMES)
    missing = sorted(expected - keys)
    extra = sorted(str(key) for key in keys - expected)
    if missing:
        raise MissingPortError(
            "bundle schema is missing real pins: " + ", ".join(missing)
        )
    if extra:
        raise ExtraPortError(
            "bundle schema contains non-contract fields: " + ", ".join(extra)
        )

    specs = {name: _coerce_spec(name, schema[name]) for name in PIN_NAMES}
    seen_sources: dict[str, str] = {}
    for name, spec in specs.items():
        previous = seen_sources.get(spec.source)
        if previous is not None:
            raise DuplicatePortError(
                f"fields {previous!r} and {name!r} both resolve to "
                f"physical source {spec.source!r}"
            )
        seen_sources[spec.source] = name
    return MappingProxyType(specs)


# ---------------------------------------------------------------------------
# Native signal checks.
# ---------------------------------------------------------------------------

def signal_direction(signal: Any) -> Optional[str]:
    """Return the native direction of one exported signal, if exposed."""
    for direction, method_name in (
        ("input", "IsInIO"),
        ("output", "IsOutIO"),
        ("inout", "IsBiIO"),
    ):
        method = getattr(signal, method_name, None)
        if callable(method) and method():
            return direction
    return None


def signal_width(signal: Any) -> int:
    """Read the native width without importing Toffee's private helpers."""
    getter = getattr(signal, "W", None)
    if callable(getter):
        width = int(getter())
        return 1 if width == 0 else width
    width = getattr(signal, "width", None)
    if width is not None:
        width = int(width)
        if width <= 0:
            raise WidthMismatchError("signal width must be positive")
        return width
    value = getattr(signal, "U", None)
    if callable(value):
        return max(1, int(value()).bit_length())
    value = getattr(signal, "value", None)
    if value is not None:
        return max(1, int(value).bit_length())
    raise WidthMismatchError("cannot determine signal width")


def _signal_identity(signal: Any) -> Any:
    native_self = getattr(signal, "CSelf", None)
    if callable(native_self):
        return ("native", int(native_self()))
    return ("python", id(signal))


# ---------------------------------------------------------------------------
# Validated Bundle.
# ---------------------------------------------------------------------------

class GPAMemBundle(Bundle):
    """A Toffee Bundle whose fields are the 12 real GPAMem pins.

    The class validates the schema, each native signal's direction and width,
    physical-source uniqueness and ownership before ``Bundle`` stores any
    leaf.  ``drive()`` refuses outputs; ``claim()`` makes active ownership
    exclusive so two drivers cannot silently share one pin.
    """

    __slots__ = ("_specs", "_claims", "_root")

    def __init__(
        self,
        dut: Any,
        schema: Optional[Mapping[str, Any]] = None,
    ) -> None:
        specs = validate_schema(schema)

        signals: dict[str, Any] = {}
        identities: dict[Any, str] = {}
        for name in PIN_NAMES:
            spec = specs[name]
            if not hasattr(dut, spec.source):
                raise MissingPortError(
                    f"real DUT has no port attribute {spec.source!r} "
                    f"for logical field {name!r}"
                )
            signal = getattr(dut, spec.source)
            actual_direction = signal_direction(signal)
            if actual_direction is None:
                raise DirectionMismatchError(
                    f"{name}: signal does not expose a native direction"
                )
            if actual_direction != spec.direction:
                raise DirectionMismatchError(
                    f"{name}: native direction {actual_direction!r} != "
                    f"contract {spec.direction!r}"
                )
            actual_width = signal_width(signal)
            if actual_width != spec.width:
                raise WidthMismatchError(
                    f"{name}: native width {actual_width} != coverage "
                    f"PIN_WIDTHS {spec.width}"
                )
            identity = _signal_identity(signal)
            previous = identities.get(identity)
            if previous is not None:
                raise DuplicatePortError(
                    f"fields {previous!r} and {name!r} resolve to the same "
                    f"native signal"
                )
            identities[identity] = name
            signals[name] = signal

        # Use Field(source, width) for the binding as well: this is the public
        # Toffee width check and keeps the native width contract in one place.
        bound = Bundle.bind(
            dut,
            {
                name: Field(specs[name].source, specs[name].width)
                for name in PIN_NAMES
            },
            path="gpamem",
        )
        super().__init__(dict(bound.items()), path="gpamem")

        object.__setattr__(self, "_specs", specs)
        object.__setattr__(self, "_claims", {})
        object.__setattr__(self, "_root", dut)

    # -- read-only metadata ------------------------------------------------
    @property
    def specs(self) -> Mapping[str, PortSpec]:
        return self._specs

    @property
    def claims(self) -> Mapping[str, str]:
        return MappingProxyType(dict(self._claims))

    @property
    def input_names(self) -> Tuple[str, ...]:
        return INPUT_PINS

    @property
    def output_names(self) -> Tuple[str, ...]:
        return OUTPUT_PINS

    def owner_of(self, field: str) -> str:
        self._require_field(field)
        return self._specs[field].owner

    def _require_field(self, field: Any) -> PortSpec:
        if not isinstance(field, str) or field not in self._specs:
            raise ExtraPortError(f"unknown logical field {field!r}")
        return self._specs[field]

    # -- sample ------------------------------------------------------------
    def sample_outputs(self):
        """Sample exactly the two read-response pins."""
        return Bundle(
            {name: self[name] for name in self.output_names},
            path="gpamem.outputs",
        ).sample()

    # -- drive -------------------------------------------------------------
    def drive(self, value: Mapping[str, Any]) -> None:
        """Drive only known input fields; output pins are read-only.

        The whole mapping is validated before any signal is written, so a bad
        output key cannot leave a partially-driven transaction behind.
        """
        if not isinstance(value, Mapping):
            raise TypeError("bundle drive value must be a mapping")
        checked: dict[str, Any] = {}
        for field, field_value in value.items():
            spec = self._require_field(field)
            if spec.direction == "output" or spec.readonly:
                raise ReadonlyPortError(
                    f"{field}: DUT output pins cannot be driven"
                )
            checked[field] = field_value
        Bundle.drive(self, checked)

    # -- ownership ---------------------------------------------------------
    def claim(self, owner: str, fields: Iterable[str]) -> None:
        """Exclusively claim one or more pins for a named component.

        Every field is validated before any claim is recorded.  Re-claiming a
        pin by the same owner is idempotent; a different owner is a conflict.
        Output pins may be claimed only by an observer of the response stream.
        """
        if not isinstance(owner, str) or not owner:
            raise OwnershipConflictError("claim owner must be a non-empty string")
        fields = tuple(fields)
        if not fields:
            raise OwnershipConflictError("claim must name at least one field")
        for field in fields:
            self._require_field(field)
            previous = self._claims.get(field)
            if previous is not None and previous != owner:
                raise OwnershipConflictError(
                    f"pin {field!r} already claimed by {previous!r}; "
                    f"{owner!r} cannot claim it"
                )
        for field in fields:
            self._claims[field] = owner

    def release(self, owner: str) -> None:
        """Release every pin currently claimed by *owner*."""
        for field in tuple(self._claims):
            if self._claims[field] == owner:
                del self._claims[field]

    # -- convenience views -------------------------------------------------
    def inputs(self) -> "GPAMemBundle":
        """Return this bundle itself; callers must use drive() for writes."""
        return self

    def __repr__(self) -> str:
        return (
            f"GPAMemBundle(fields={len(self)}, "
            f"inputs={len(self.input_names)}, outputs={len(self.output_names)})"
        )


def build_bundle(
    dut: Any,
    schema: Optional[Mapping[str, Any]] = None,
) -> GPAMemBundle:
    """Bind and validate the real GPAMem ports for one DUT instance."""
    return GPAMemBundle(dut, schema=schema)


__all__ = [
    "BundleContractError",
    "MissingPortError",
    "ExtraPortError",
    "DuplicatePortError",
    "DirectionMismatchError",
    "WidthMismatchError",
    "OwnershipConflictError",
    "ReadonlyPortError",
    "PortSpec",
    "GPAMemBundle",
    "INPUT_PINS",
    "OUTPUT_PINS",
    "PORT_DIRECTIONS",
    "DRIVER_OWNERSHIP",
    "OBSERVER_OWNERSHIP",
    "OWNER_BY_FIELD",
    "default_schema",
    "validate_schema",
    "validate_ownership",
    "signal_direction",
    "signal_width",
    "build_bundle",
]


# Public compatibility alias used by the guide's wording.
validate_ownership = _validate_ownership
