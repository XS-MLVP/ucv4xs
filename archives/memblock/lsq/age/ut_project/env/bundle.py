"""Typed Toffee Bundle port map for the real exported AgeDetector_36 RTL.

The native package (`ut_project/dut/AgeDetector_36`) exports exactly eight
pins for the actual 12-entry / 3-enq RTL:

  inputs : clock, reset, io_enq_0/1/2[11:0], io_deq[11:0], io_ready[11:0]
  output : io_out[11:0]

This module is the single source of truth for field existence, direction,
width, interface role, and single-driver ownership.  Binding against the real
DUT rejects missing fields, wrong widths, wrong directions, unmapped extra
ports, and duplicate/conflicting driver claims instead of silently zero
filling or widening the exported interface.  Internal RTL registers
(`age_*`) are deliberately not bound or exposed.
"""

from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType
from typing import Any, Dict, Iterable, Mapping, Optional, Tuple

from toffee import Bundle, Field, Role
from toffee.data import signal_width

NUM_ENTRIES = 12
NUM_ENQ = 3

INPUT = "input"
OUTPUT = "output"


class BundleBindingError(ValueError):
    """Raised when the real exported DUT ports do not match the Bundle schema."""


@dataclass(frozen=True)
class PortSpec:
    """Declared public port contract for one real exported DUT pin."""

    name: str
    direction: str
    width: int
    interface_role: str
    driver_owner: str
    toffee_role: Optional[Role] = None
    description: str = ""


# The only legal public interface roles of this DUT.  Each signal appears
# exactly once; no internal register or synthetic helper port is included.
INTERFACE_ROLES: Mapping[str, Tuple[str, ...]] = MappingProxyType(
    {
        "clock_source": ("clock",),
        "reset_source": ("reset",),
        "enq_producer": ("io_enq_0", "io_enq_1", "io_enq_2"),
        "deq_producer": ("io_deq",),
        "ready_producer": ("io_ready",),
        "output_consumer": ("io_out",),
    }
)

PORT_SPECS: Tuple[PortSpec, ...] = (
    PortSpec(
        "clock",
        INPUT,
        1,
        "clock_source",
        "harness",
        None,
        "Rising-edge sampling clock for enq/deq/ready state updates",
    ),
    PortSpec(
        "reset",
        INPUT,
        1,
        "reset_source",
        "harness",
        None,
        "Asynchronous active-high reset clearing all age state",
    ),
    PortSpec(
        "io_enq_0",
        INPUT,
        NUM_ENTRIES,
        "enq_producer",
        "producer.enq",
        Role.PRODUCER,
        "Enq port 0: 0 or one-hot entry ID, oldest within a same-cycle multi-enq",
    ),
    PortSpec(
        "io_enq_1",
        INPUT,
        NUM_ENTRIES,
        "enq_producer",
        "producer.enq",
        Role.PRODUCER,
        "Enq port 1: 0 or one-hot entry ID, ordered after port 0",
    ),
    PortSpec(
        "io_enq_2",
        INPUT,
        NUM_ENTRIES,
        "enq_producer",
        "producer.enq",
        Role.PRODUCER,
        "Enq port 2: 0 or one-hot entry ID, youngest within a same-cycle multi-enq",
    ),
    PortSpec(
        "io_deq",
        INPUT,
        NUM_ENTRIES,
        "deq_producer",
        "producer.deq",
        Role.PRODUCER,
        "Dequeue bitmap; same-cycle same-ID enq/deq gives delete priority",
    ),
    PortSpec(
        "io_ready",
        INPUT,
        NUM_ENTRIES,
        "ready_producer",
        "producer.ready",
        Role.PRODUCER,
        "Caller-provided eligible subset of currently alive entries",
    ),
    PortSpec(
        "io_out",
        OUTPUT,
        NUM_ENTRIES,
        "output_consumer",
        "consumer.monitor",
        Role.CONSUMER,
        "One-hot oldest eligible entry, or all zero for an empty ready subset",
    ),
)

PORT_SPECS_BY_NAME: Mapping[str, PortSpec] = MappingProxyType(
    {spec.name: spec for spec in PORT_SPECS}
)

# Each input signal is owned by exactly one driver group; the output belongs to
# the passive observation path.  Groups are deliberately non-overlapping.
INPUT_OWNER_FIELDS: Mapping[str, Tuple[str, ...]] = MappingProxyType(
    {
        "harness": INTERFACE_ROLES["clock_source"] + INTERFACE_ROLES["reset_source"],
        "producer.enq": INTERFACE_ROLES["enq_producer"],
        "producer.deq": INTERFACE_ROLES["deq_producer"],
        "producer.ready": INTERFACE_ROLES["ready_producer"],
    }
)
OUTPUT_FIELDS: Tuple[str, ...] = INTERFACE_ROLES["output_consumer"]


def _signal_direction(name: str, signal: Any) -> str:
    """Return the real pin direction reported by the bound XData signal."""
    is_out = getattr(signal, "IsOutIO", None)
    is_in = getattr(signal, "IsInIO", None)
    if not callable(is_out) or not callable(is_in):
        raise BundleBindingError(
            f"port {name!r} is not a directional Toffee/XData signal: {type(signal)!r}"
        )
    out, inp = bool(is_out()), bool(is_in())
    if out == inp:
        raise BundleBindingError(
            f"port {name!r} has ambiguous direction: IsOutIO={out}, IsInIO={inp}"
        )
    return OUTPUT if out else INPUT


def _actual_exported_port_names(dut: Any) -> Optional[Tuple[str, ...]]:
    """Read the real exported leaf port names from the native DUT port table."""
    get_xport = getattr(dut, "GetXPort", None)
    if not callable(get_xport):
        return None
    xport = get_xport()
    get_keys = getattr(xport, "GetKeys", None)
    if not callable(get_keys):
        return None
    return tuple(str(name) for name in get_keys())


def validate_port_schema(dut: Any) -> Dict[str, Any]:
    """Validate the declared schema against the real exported DUT ports.

    Returns the resolved signals keyed by field name.  Any missing field, wrong
    width, wrong direction, duplicated signal object, or unmapped extra
    exported port raises `BundleBindingError`; nothing is defaulted to zero.
    """
    actual_names = _actual_exported_port_names(dut)
    if actual_names is not None:
        if len(set(actual_names)) != len(actual_names):
            raise BundleBindingError(
                f"exported port table contains duplicate names: {actual_names!r}"
            )
        declared = set(PORT_SPECS_BY_NAME)
        actual = set(actual_names)
        missing = sorted(declared - actual)
        unexpected = sorted(actual - declared)
        if missing:
            raise BundleBindingError(
                f"declared Bundle fields missing from exported DUT ports: {missing}"
            )
        if unexpected:
            raise BundleBindingError(
                f"exported DUT ports not mapped by Bundle schema: {unexpected}"
            )

    signals: Dict[str, Any] = {}
    seen_ids: Dict[int, str] = {}
    for spec in PORT_SPECS:
        try:
            signal = getattr(dut, spec.name)
        except AttributeError as error:
            raise BundleBindingError(
                f"missing DUT port for Bundle field {spec.name!r}"
            ) from error
        direction = _signal_direction(spec.name, signal)
        if direction != spec.direction:
            raise BundleBindingError(
                f"port {spec.name!r} direction mismatch: expected={spec.direction}, "
                f"actual={direction}"
            )
        width = int(signal_width(signal))
        if width != spec.width:
            raise BundleBindingError(
                f"port {spec.name!r} width mismatch: expected={spec.width}, actual={width}"
            )
        identity = id(signal)
        if identity in seen_ids:
            raise BundleBindingError(
                f"duplicate Bundle field binding: {spec.name!r} aliases {seen_ids[identity]!r}"
            )
        seen_ids[identity] = spec.name
        signals[spec.name] = signal
    return signals


def build_bundle(dut: Any, *, path: str = "agedetector36") -> Bundle:
    """Bind the real DUT ports through one Toffee Bundle with width checks."""
    validate_port_schema(dut)
    schema = {spec.name: Field(spec.name, spec.width) for spec in PORT_SPECS}
    try:
        return Bundle.bind(dut, schema, path=path)
    except (AttributeError, ValueError, TypeError) as error:
        raise BundleBindingError(f"Toffee Bundle.bind failed for {path}: {error}") from error


class PortOwnership:
    """Single-driver ownership ledger for the declared public ports."""

    def __init__(self, specs: Iterable[PortSpec] = PORT_SPECS) -> None:
        self._specs: Mapping[str, PortSpec] = MappingProxyType(
            {spec.name: spec for spec in specs}
        )
        self._claims: Dict[str, str] = {}

    def claim(self, field_name: str, owner: str) -> None:
        spec = self._specs.get(field_name)
        if spec is None:
            raise BundleBindingError(f"unknown port field for claim: {field_name!r}")
        if spec.direction != INPUT:
            raise BundleBindingError(
                f"output port {field_name!r} cannot be claimed by a driver"
            )
        if owner != spec.driver_owner:
            raise BundleBindingError(
                f"claim conflict for {field_name!r}: legal owner is "
                f"{spec.driver_owner!r}, got {owner!r}"
            )
        previous = self._claims.get(field_name)
        if previous is not None:
            raise BundleBindingError(
                f"duplicate driver claim for {field_name!r}: already claimed by "
                f"{previous!r}, new claim from {owner!r}"
            )
        self._claims[field_name] = owner

    def claim_group(self, owner: str, fields: Iterable[str]) -> None:
        for field_name in fields:
            self.claim(field_name, owner)

    def owner_of(self, field_name: str) -> Optional[str]:
        return self._claims.get(field_name)

    def claims(self) -> Mapping[str, str]:
        return MappingProxyType(dict(self._claims))

    def verify_complete(self) -> None:
        missing = [
            spec.name
            for spec in self._specs.values()
            if spec.direction == INPUT and spec.name not in self._claims
        ]
        if missing:
            raise BundleBindingError(f"unclaimed input ports: {missing}")


class BoundAgeDetectorPorts:
    """Bound real DUT ports grouped by legal interface role and unique owner."""

    def __init__(self, dut: Any, *, path: str = "agedetector36") -> None:
        self.dut = dut
        self.path = path
        self.bundle: Bundle = build_bundle(dut, path=path)
        self.ownership = PortOwnership(PORT_SPECS)
        self._driver_bundles: Dict[str, Bundle] = {}
        for owner, fields in INPUT_OWNER_FIELDS.items():
            self.ownership.claim_group(owner, fields)
            self._driver_bundles[owner] = Bundle(
                {name: self.bundle[name] for name in fields},
                path=f"{path}.{owner}",
            )
        self.ownership.verify_complete()
        self.outputs: Bundle = Bundle(
            {name: self.bundle[name] for name in OUTPUT_FIELDS},
            path=f"{path}.outputs",
        )

    def driver_bundle(self, owner: str) -> Bundle:
        """Return the unique driver-facing Bundle for one legal owner."""
        try:
            return self._driver_bundles[owner]
        except KeyError as error:
            raise BundleBindingError(
                f"unknown or output driver owner: {owner!r}"
            ) from error

    def signals_for(self, owner: str) -> Tuple[Any, ...]:
        """Return the real XData leaves owned by one driver group."""
        try:
            fields = INPUT_OWNER_FIELDS[owner]
        except KeyError as error:
            raise BundleBindingError(
                f"unknown driver owner: {owner!r}"
            ) from error
        return tuple(self.bundle[name] for name in fields)

    def output_signals(self) -> Tuple[Any, ...]:
        return tuple(self.bundle[name] for name in OUTPUT_FIELDS)

    @property
    def harness(self) -> Bundle:
        return self.driver_bundle("harness")

    @property
    def enq(self) -> Bundle:
        return self.driver_bundle("producer.enq")

    @property
    def deq(self) -> Bundle:
        return self.driver_bundle("producer.deq")

    @property
    def ready(self) -> Bundle:
        return self.driver_bundle("producer.ready")

    def sample(self):
        """Return an immutable snapshot of every bound public port."""
        return self.bundle.sample()

    def sample_outputs(self):
        """Return an immutable snapshot of the public output ports only."""
        return self.outputs.sample()

    def interface_roles(self) -> Mapping[str, Tuple[str, ...]]:
        """Return the legal public interface roles exposed by this DUT."""
        return INTERFACE_ROLES
