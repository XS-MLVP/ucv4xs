"""Toffee Bundle mapping for the real LoadUnitS4 generated ports.

LoadUnitS4 is a purely combinational S4 pass-through stage: 44 input pins
(`io_pipeIn_valid` plus 43 payload fields, 302 bit) and 44 output pins
(`io_unalignConcat_valid` plus the same 43 payload fields, 302 bit).
Port names, directions and widths follow
`ut_project/docs/spec/design/LoadUnitS4.md` section 2.2 and the generated
`dut/LoadUnitS4/__init__.py` wrapper.

Binding is intentionally strict:

* every required physical port must exist and be mapped exactly once;
* unexpected or unmapped `io_*` ports are rejected;
* direction is checked against the real XData metadata (in vs out);
* width is checked against both the design-spec field table and the real pin;
* one physical port has exactly one logical owner (no duplicate claims);
* missing fields are never silently filled with zero.
"""

from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType
from typing import Any, Mapping, Sequence

from toffee import Bundle, Field
from toffee.signals import signal_width


INPUT_PREFIX = "io_pipeIn_"
OUTPUT_PREFIX = "io_unalignConcat_"
INPUT_BITS_PREFIX = INPUT_PREFIX + "bits_"
OUTPUT_BITS_PREFIX = OUTPUT_PREFIX + "bits_"


class BundleBindingError(RuntimeError):
    """Base error for LoadUnitS4 Bundle port/ownership violations."""


class MissingPortError(BundleBindingError):
    """A required real DUT port is absent from the DUT or the Bundle."""


class UnexpectedPortError(BundleBindingError):
    """An extra/unmapped port or field is present."""


class PortDirectionError(BundleBindingError):
    """A port has the wrong direction for its Bundle side."""


class PortWidthError(BundleBindingError):
    """A port width differs from the design-spec / declared width."""


class PortOwnershipError(BundleBindingError):
    """A physical port is claimed more than once or owned redundantly."""


@dataclass(frozen=True, slots=True)
class PayloadField:
    """One exported payload field pair shared by input and output ports."""

    name: str
    width: int

    @property
    def input_port(self) -> str:
        return INPUT_BITS_PREFIX + self.name

    @property
    def output_port(self) -> str:
        return OUTPUT_BITS_PREFIX + self.name


# 43 exported payload fields from design-spec section 2.2 (301 bit).
PAYLOAD_FIELDS: tuple[PayloadField, ...] = (
    PayloadField("entrance", 8),
    PayloadField("uop_exceptionVec_23", 1),
    PayloadField("uop_exceptionVec_21", 1),
    PayloadField("uop_exceptionVec_19", 1),
    PayloadField("uop_exceptionVec_15", 1),
    PayloadField("uop_exceptionVec_13", 1),
    PayloadField("uop_exceptionVec_7", 1),
    PayloadField("uop_exceptionVec_6", 1),
    PayloadField("uop_exceptionVec_5", 1),
    PayloadField("uop_exceptionVec_4", 1),
    PayloadField("uop_exceptionVec_3", 1),
    PayloadField("uop_trigger", 4),
    PayloadField("vaddr", 50),
    PayloadField("fullva", 64),
    PayloadField("mask", 16),
    PayloadField("paddr", 48),
    PayloadField("tlbException_vaNeedExt", 1),
    PayloadField("gpaddr", 64),
    PayloadField("isForVSnonLeafPTE", 1),
    PayloadField("mshrId", 4),
    PayloadField("replayQueueIdx", 6),
    PayloadField("cause_0", 1),
    PayloadField("cause_1", 1),
    PayloadField("cause_2", 1),
    PayloadField("cause_3", 1),
    PayloadField("cause_4", 1),
    PayloadField("cause_5", 1),
    PayloadField("cause_6", 1),
    PayloadField("cause_8", 1),
    PayloadField("cause_9", 1),
    PayloadField("cause_10", 1),
    PayloadField("cause_11", 1),
    PayloadField("specialModeReplay", 1),
    PayloadField("handledByMSHR", 1),
    PayloadField("tlbId", 4),
    PayloadField("tlbFull", 1),
    PayloadField("causeOrR", 1),
    PayloadField("matchInvalid", 1),
    PayloadField("shouldWakeup", 1),
    PayloadField("hasException", 1),
    PayloadField("headAlwaysWriteback", 1),
    PayloadField("writebackDependOnTail", 1),
    PayloadField("shouldRarViolation", 1),
)

VALID_PORT_INPUT = INPUT_PREFIX + "valid"
VALID_PORT_OUTPUT = OUTPUT_PREFIX + "valid"
PAYLOAD_FIELD_NAMES: tuple[str, ...] = tuple(field.name for field in PAYLOAD_FIELDS)


@dataclass(frozen=True, slots=True)
class PortExpectation:
    """Metadata for one logical Bundle leaf backed by one physical DUT pin."""

    leaf_path: str
    port_name: str
    direction: str
    width: int
    owner: str


def _payload_width_check() -> None:
    if len(PAYLOAD_FIELDS) != 43:
        raise ValueError(f"expected 43 payload fields, got {len(PAYLOAD_FIELDS)}")
    names = [field.name for field in PAYLOAD_FIELDS]
    if len(set(names)) != len(names):
        raise ValueError("payload field names must be unique")
    if any(field.width <= 0 for field in PAYLOAD_FIELDS):
        raise ValueError("payload field widths must be positive")
    if sum(field.width for field in PAYLOAD_FIELDS) != 301:
        raise ValueError("payload field widths must total 301 bits")


def _looks_like_xdata(value: Any) -> bool:
    return all(
        callable(getattr(value, attr, None))
        for attr in ("IsInIO", "IsOutIO", "IsBiIO", "W", "Set")
    )


def _discover_pins(dut: Any) -> dict[str, Any]:
    """Return every real XData pin exposed by the generated DUT wrapper."""
    pins: dict[str, Any] = {}
    for name, value in vars(dut).items():
        if _looks_like_xdata(value):
            pins[name] = value
    return pins


def _direction(pin: Any) -> str:
    is_in = bool(pin.IsInIO())
    is_out = bool(pin.IsOutIO())
    is_bi = bool(pin.IsBiIO())
    if is_bi or (is_in and is_out):
        return "inout"
    if is_in:
        return "in"
    if is_out:
        return "out"
    return "unknown"


def build_port_expectations(
    fields: Sequence[PayloadField] = PAYLOAD_FIELDS,
) -> tuple[PortExpectation, ...]:
    """Build the complete 88-port expectation table from the field list."""
    if not fields:
        raise MissingPortError("payload field list cannot be empty")
    names = [field.name for field in fields]
    if len(set(names)) != len(names):
        duplicates = sorted({name for name in names if names.count(name) > 1})
        raise PortOwnershipError(f"duplicate payload field names: {duplicates}")
    expectations: list[PortExpectation] = [
        PortExpectation(
            leaf_path="pipe_in.valid",
            port_name=VALID_PORT_INPUT,
            direction="in",
            width=1,
            owner="pipe_in",
        ),
        PortExpectation(
            leaf_path="unalign_concat.valid",
            port_name=VALID_PORT_OUTPUT,
            direction="out",
            width=1,
            owner="unalign_concat",
        ),
    ]
    for field in fields:
        expectations.append(
            PortExpectation(
                leaf_path=f"pipe_in.bits.{field.name}",
                port_name=field.input_port,
                direction="in",
                width=field.width,
                owner="pipe_in",
            )
        )
        expectations.append(
            PortExpectation(
                leaf_path=f"unalign_concat.bits.{field.name}",
                port_name=field.output_port,
                direction="out",
                width=field.width,
                owner="unalign_concat",
            )
        )
    port_names = [entry.port_name for entry in expectations]
    if len(set(port_names)) != len(port_names):
        duplicates = sorted({name for name in port_names if port_names.count(name) > 1})
        raise PortOwnershipError(f"duplicate physical ports in mapping: {duplicates}")
    return tuple(expectations)


def validate_pin_table(
    actual_pins: Mapping[str, Any],
    expectations: Sequence[PortExpectation],
) -> None:
    """Check presence, direction, width and unique pin objects."""
    expected_by_port = {entry.port_name: entry for entry in expectations}
    if len(expected_by_port) != len(expectations):
        raise PortOwnershipError("expectation table maps a physical port more than once")

    actual_io = {
        name: pin
        for name, pin in actual_pins.items()
        if name.startswith(INPUT_PREFIX) or name.startswith(OUTPUT_PREFIX)
    }
    missing = sorted(set(expected_by_port) - set(actual_io))
    if missing:
        raise MissingPortError(f"missing real DUT ports: {missing}")
    extra = sorted(set(actual_io) - set(expected_by_port))
    if extra:
        raise UnexpectedPortError(f"unmapped real DUT ports: {extra}")

    seen_objects: dict[int, str] = {}
    for port_name, entry in expected_by_port.items():
        pin = actual_io[port_name]
        object_id = id(pin)
        if object_id in seen_objects:
            raise PortOwnershipError(
                f"physical port {port_name!r} shares its XData object with "
                f"{seen_objects[object_id]!r}"
            )
        seen_objects[object_id] = port_name
        direction = _direction(pin)
        if direction != entry.direction:
            raise PortDirectionError(
                f"port {port_name!r} direction mismatch: expected={entry.direction}, "
                f"actual={direction} (owner={entry.owner})"
            )
        width = signal_width(pin)
        if width != entry.width:
            raise PortWidthError(
                f"port {port_name!r} width mismatch: expected={entry.width}, actual={width}"
            )


def validate_bound_bundle(
    bound: Bundle,
    expectations: Sequence[PortExpectation],
    actual_pins: Mapping[str, Any],
    *,
    owner: str,
) -> dict[str, str]:
    """Validate the bound Bundle leaves against metadata and real pin identities.

    Returns the physical-port -> logical-leaf ownership map for this side.
    """
    side_expectations = [entry for entry in expectations if entry.owner == owner]
    expected_by_leaf = {entry.leaf_path: entry for entry in side_expectations}
    bound_leaves = dict(bound.leaves())

    missing_leaves = sorted(set(expected_by_leaf) - set(bound_leaves))
    if missing_leaves:
        raise MissingPortError(
            f"{owner} Bundle is missing logical fields: {missing_leaves}"
        )
    extra_leaves = sorted(set(bound_leaves) - set(expected_by_leaf))
    if extra_leaves:
        raise UnexpectedPortError(
            f"{owner} Bundle contains unmapped logical fields: {extra_leaves}"
        )

    ownership: dict[str, str] = {}
    seen_objects: dict[int, str] = {}
    for leaf_path, entry in expected_by_leaf.items():
        pin = bound_leaves[leaf_path]
        real_pin = actual_pins[entry.port_name]
        if pin is not real_pin:
            raise PortOwnershipError(
                f"{leaf_path} is not bound to the real port {entry.port_name}"
            )
        object_id = id(pin)
        if object_id in seen_objects:
            raise PortOwnershipError(
                f"{leaf_path} repeats physical pin ownership already held by "
                f"{seen_objects[object_id]}"
            )
        seen_objects[object_id] = leaf_path
        direction = _direction(pin)
        if direction != entry.direction:
            raise PortDirectionError(
                f"{leaf_path} ({entry.port_name}) direction mismatch: "
                f"expected={entry.direction}, actual={direction}"
            )
        width = signal_width(pin)
        if width != entry.width:
            raise PortWidthError(
                f"{leaf_path} ({entry.port_name}) width mismatch: "
                f"expected={entry.width}, actual={width}"
            )
        if entry.port_name in ownership:
            raise PortOwnershipError(
                f"physical port {entry.port_name!r} already owned by "
                f"{ownership[entry.port_name]}"
            )
        ownership[entry.port_name] = leaf_path
    return ownership


def _schema_for(
    fields: Sequence[PayloadField],
    *,
    valid_port: str,
    bits_prefix: str,
) -> dict[str, Any]:
    return {
        "valid": Field(valid_port, 1),
        "bits": {
            field.name: Field(bits_prefix + field.name, field.width)
            for field in fields
        },
    }


class LoadUnitS4Bundle:
    """Two-sided Bundle view over the real LoadUnitS4 ports with strict checks."""

    __slots__ = (
        "pipe_in",
        "unalign_concat",
        "expectations",
        "port_owner",
        "fields",
    )

    def __init__(
        self,
        *,
        pipe_in: Bundle,
        unalign_concat: Bundle,
        expectations: tuple[PortExpectation, ...],
        port_owner: Mapping[str, str],
    ) -> None:
        self.pipe_in = pipe_in
        self.unalign_concat = unalign_concat
        self.expectations = expectations
        self.port_owner = MappingProxyType(dict(port_owner))
        self.fields = PAYLOAD_FIELDS

    @classmethod
    def bind(
        cls,
        dut: Any,
        *,
        fields: Sequence[PayloadField] = PAYLOAD_FIELDS,
    ) -> "LoadUnitS4Bundle":
        """Bind both sides to the real DUT through Toffee Bundle.bind."""
        _payload_width_check()
        expectations = build_port_expectations(fields)
        actual_pins = _discover_pins(dut)
        validate_pin_table(actual_pins, expectations)

        input_schema = _schema_for(
            fields,
            valid_port=VALID_PORT_INPUT,
            bits_prefix=INPUT_BITS_PREFIX,
        )
        output_schema = _schema_for(
            fields,
            valid_port=VALID_PORT_OUTPUT,
            bits_prefix=OUTPUT_BITS_PREFIX,
        )
        try:
            pipe_in = Bundle.bind(dut, input_schema, path="pipe_in")
            unalign_concat = Bundle.bind(dut, output_schema, path="unalign_concat")
        except Exception as error:  # keep the Toffee error chain for diagnosis
            raise BundleBindingError(f"Toffee Bundle.bind failed: {error}") from error

        input_owner = validate_bound_bundle(
            pipe_in, expectations, actual_pins, owner="pipe_in"
        )
        output_owner = validate_bound_bundle(
            unalign_concat, expectations, actual_pins, owner="unalign_concat"
        )
        overlap = sorted(set(input_owner) & set(output_owner))
        if overlap:
            raise PortOwnershipError(f"ports claimed by both sides: {overlap}")

        return cls(
            pipe_in=pipe_in,
            unalign_concat=unalign_concat,
            expectations=expectations,
            port_owner={**input_owner, **output_owner},
        )

    @property
    def inputs(self) -> Bundle:
        return self.pipe_in

    @property
    def outputs(self) -> Bundle:
        return self.unalign_concat

    @property
    def payload_names(self) -> tuple[str, ...]:
        return tuple(field.name for field in self.fields)

    def input_signals(self) -> tuple[Any, ...]:
        """Physical input leaves in deterministic Bundle order."""
        return tuple(pin for _, pin in self.pipe_in.leaves())

    def output_signals(self) -> tuple[Any, ...]:
        """Physical output leaves in deterministic Bundle order."""
        return tuple(pin for _, pin in self.unalign_concat.leaves())

    def input_names(self) -> tuple[str, ...]:
        return tuple(
            entry.port_name
            for entry in self.expectations
            if entry.direction == "in"
        )

    def output_names(self) -> tuple[str, ...]:
        return tuple(
            entry.port_name
            for entry in self.expectations
            if entry.direction == "out"
        )

    def assert_port_owner(self, port_name: str, expected_leaf: str) -> None:
        """Raise if a physical port is not exclusively owned by expected_leaf."""
        actual = self.port_owner.get(port_name)
        if actual != expected_leaf:
            raise PortOwnershipError(
                f"port {port_name!r} ownership mismatch: "
                f"expected={expected_leaf!r}, actual={actual!r}"
            )
