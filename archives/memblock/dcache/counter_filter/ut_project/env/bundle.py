"""CounterFilter port Bundle, direction/width validation and unique ownership.

The port inventory below is the real exported interface of
`ut_project/dut/CounterFilter` and matches
`ut_project/docs/spec/design/CounterFilter.md` section 2.1:

* `clock`, `reset` (inputs, 1 bit)
* 3 x `io_ld_in_i` (`valid` 1 bit, `bits_idx` 8 bits, `bits_way` 2 bits, inputs)
* 3 x `io_query_i` (`req_valid` 1 bit, `req_bits_idx` 8 bits,
  `req_bits_way` 2 bits inputs; `resp` 1 bit output)

There is no `ready`, response-valid handshake, dequeue/flush control, occupancy or
error port in the generated interface, so this module intentionally does not add
one.  Missing exported ports, width mismatches, direction mismatches and duplicate
driver claims are hard errors: no field is silently filled with zero and no output
port is accepted as a driver target.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterable, Mapping

from toffee import Bundle, Field
from toffee.signals import signal_width

DUT_NAME = "CounterFilter"


@dataclass(frozen=True, slots=True)
class PortSpec:
    """One exported CounterFilter port and its binding contract."""

    name: str
    direction: str  # "input" or "output"
    width: int
    channel: str
    role: str

    def __post_init__(self) -> None:
        if self.direction not in ("input", "output"):
            raise ValueError(f"invalid port direction for {self.name}: {self.direction!r}")
        if not isinstance(self.width, int) or self.width <= 0:
            raise ValueError(f"invalid port width for {self.name}: {self.width!r}")
        if not self.name or not self.channel:
            raise ValueError("port name and channel must be non-empty")


# The 23 real exported ports, written out explicitly (not derived from RTL at
# import time) so a missing or extra port is detected instead of silently
# defaulted.  Widths are the physical port widths from CounterFilter.sv L46-L70.
PORT_SPECS: tuple[PortSpec, ...] = (
    PortSpec("clock", "input", 1, "clock", "unique clock; all state updates on posedge"),
    PortSpec("reset", "input", 1, "reset", "asynchronous active-high reset"),
    PortSpec("io_ld_in_0_valid", "input", 1, "ld_in_0", "enqueue port 0 valid (ValidIO, no ready)"),
    PortSpec("io_ld_in_0_bits_idx", "input", 8, "ld_in_0", "enqueue port 0 set index"),
    PortSpec("io_ld_in_0_bits_way", "input", 2, "ld_in_0", "enqueue port 0 way"),
    PortSpec("io_ld_in_1_valid", "input", 1, "ld_in_1", "enqueue port 1 valid (ValidIO, no ready)"),
    PortSpec("io_ld_in_1_bits_idx", "input", 8, "ld_in_1", "enqueue port 1 set index"),
    PortSpec("io_ld_in_1_bits_way", "input", 2, "ld_in_1", "enqueue port 1 way"),
    PortSpec("io_ld_in_2_valid", "input", 1, "ld_in_2", "enqueue port 2 valid (ValidIO, no ready)"),
    PortSpec("io_ld_in_2_bits_idx", "input", 8, "ld_in_2", "enqueue port 2 set index"),
    PortSpec("io_ld_in_2_bits_way", "input", 2, "ld_in_2", "enqueue port 2 way"),
    PortSpec("io_query_0_req_valid", "input", 1, "query_0", "query port 0 request valid"),
    PortSpec("io_query_0_req_bits_idx", "input", 8, "query_0", "query port 0 set index"),
    PortSpec("io_query_0_req_bits_way", "input", 2, "query_0", "query port 0 way"),
    PortSpec("io_query_0_resp", "output", 1, "query_0", "same-cycle combinational hit response"),
    PortSpec("io_query_1_req_valid", "input", 1, "query_1", "query port 1 request valid"),
    PortSpec("io_query_1_req_bits_idx", "input", 8, "query_1", "query port 1 set index"),
    PortSpec("io_query_1_req_bits_way", "input", 2, "query_1", "query port 1 way"),
    PortSpec("io_query_1_resp", "output", 1, "query_1", "same-cycle combinational hit response"),
    PortSpec("io_query_2_req_valid", "input", 1, "query_2", "query port 2 request valid"),
    PortSpec("io_query_2_req_bits_idx", "input", 8, "query_2", "query port 2 set index"),
    PortSpec("io_query_2_req_bits_way", "input", 2, "query_2", "query port 2 way"),
    PortSpec("io_query_2_resp", "output", 1, "query_2", "same-cycle combinational hit response"),
)

PORTS_BY_NAME: dict[str, PortSpec] = {spec.name: spec for spec in PORT_SPECS}
EXPECTED_PORT_NAMES: tuple[str, ...] = tuple(spec.name for spec in PORT_SPECS)
INPUT_PORT_NAMES: tuple[str, ...] = tuple(
    spec.name for spec in PORT_SPECS if spec.direction == "input"
)
OUTPUT_PORT_NAMES: tuple[str, ...] = tuple(
    spec.name for spec in PORT_SPECS if spec.direction == "output"
)


class OwnershipConflictError(ValueError):
    """Raised when two drivers/owners claim the same input port."""


class PortOwnership:
    """Exclusive drive-ownership registry for exported input ports.

    A port is driven by exactly one owner.  A second claim raises
    :class:`OwnershipConflictError`; output ports cannot be claimed as drive
    targets.  `validate_complete` requires every input port to have exactly one
    owner, so an unowned input cannot be silently filled by default zeros.
    """

    def __init__(self, specs: Iterable[PortSpec] = PORT_SPECS) -> None:
        self._specs = {spec.name: spec for spec in specs}
        self._owners: dict[str, str] = {}
        self._claims: dict[str, tuple[str, ...]] = {}

    def claim_driver(self, owner: str, ports: Iterable[str]) -> tuple[str, ...]:
        if not isinstance(owner, str) or not owner.strip():
            raise ValueError("driver owner must be a non-empty string")
        names = tuple(ports)
        if not names:
            raise ValueError(f"owner {owner!r} must claim at least one input port")
        if len(set(names)) != len(names):
            raise ValueError(f"owner {owner!r} claimed a duplicate port name: {names!r}")
        for name in names:
            spec = self._specs.get(name)
            if spec is None:
                raise ValueError(f"unknown CounterFilter port claimed by {owner!r}: {name!r}")
            if spec.direction != "input":
                raise ValueError(
                    f"{name!r} is an output and cannot be claimed as a drive target "
                    f"(owner {owner!r})"
                )
            previous = self._owners.get(name)
            if previous is not None:
                raise OwnershipConflictError(
                    f"port {name!r} is already claimed by {previous!r}; "
                    f"conflicting claim from {owner!r}"
                )
        for name in names:
            self._owners[name] = owner
        self._claims[owner] = names
        return names

    def owner_of(self, port: str) -> str | None:
        return self._owners.get(port)

    @property
    def claims(self) -> Mapping[str, tuple[str, ...]]:
        return dict(self._claims)

    def validate_complete(self) -> None:
        expected = {
            name for name, spec in self._specs.items() if spec.direction == "input"
        }
        claimed = set(self._owners)
        missing = sorted(expected - claimed)
        extra = sorted(claimed - expected)
        if missing:
            raise ValueError(
                "unclaimed input ports would be silently defaulted: " + ", ".join(missing)
            )
        if extra:
            raise ValueError("unexpected claimed ports: " + ", ".join(extra))


# Canonical ownership for the CounterFilter environment.  Inputs are partitioned
# by channel; query responses are outputs and are sampled, never driven.
DEFAULT_DRIVER_OWNERS: dict[str, tuple[str, ...]] = {
    "clock_backend": ("clock",),
    "reset_sequencer": ("reset",),
    "enqueue_driver": (
        "io_ld_in_0_valid",
        "io_ld_in_0_bits_idx",
        "io_ld_in_0_bits_way",
        "io_ld_in_1_valid",
        "io_ld_in_1_bits_idx",
        "io_ld_in_1_bits_way",
        "io_ld_in_2_valid",
        "io_ld_in_2_bits_idx",
        "io_ld_in_2_bits_way",
    ),
    "query_driver": (
        "io_query_0_req_valid",
        "io_query_0_req_bits_idx",
        "io_query_0_req_bits_way",
        "io_query_1_req_valid",
        "io_query_1_req_bits_idx",
        "io_query_1_req_bits_way",
        "io_query_2_req_valid",
        "io_query_2_req_bits_idx",
        "io_query_2_req_bits_way",
    ),
}


def create_default_ownership() -> PortOwnership:
    """Create and validate the canonical exclusive input ownership."""

    ownership = PortOwnership()
    for owner, ports in DEFAULT_DRIVER_OWNERS.items():
        ownership.claim_driver(owner, ports)
    ownership.validate_complete()
    return ownership


def _lookup_port(root: Any, name: str) -> Any:
    if isinstance(root, Mapping):
        if name not in root:
            raise KeyError(name)
        return root[name]
    return getattr(root, name)


def validate_exported_ports(root: Any) -> None:
    """Validate real port presence, widths and directions before binding.

    This runs against the supplied root (the native DUT or a test double of its
    exported ports).  It collects all mismatches so a missing port is reported by
    name and is never replaced with a default zero value.
    """

    missing: list[str] = []
    width_errors: list[str] = []
    direction_errors: list[str] = []
    for spec in PORT_SPECS:
        try:
            signal = _lookup_port(root, spec.name)
        except (AttributeError, KeyError):
            missing.append(spec.name)
            continue
        try:
            actual_width = signal_width(signal)
        except Exception as exc:  # pragma: no cover - defensive diagnostic
            width_errors.append(f"{spec.name}: cannot read width ({exc})")
            continue
        if actual_width != spec.width:
            width_errors.append(
                f"{spec.name}: expected width {spec.width}, actual {actual_width}"
            )
        is_out_fn = getattr(signal, "IsOutIO", None)
        is_in_fn = getattr(signal, "IsInIO", None)
        if not callable(is_out_fn) or not callable(is_in_fn):
            direction_errors.append(
                f"{spec.name}: signal exposes no IsOutIO/IsInIO direction introspection"
            )
            continue
        is_out = bool(is_out_fn())
        is_in = bool(is_in_fn())
        if spec.direction == "output" and not (is_out and not is_in):
            direction_errors.append(
                f"{spec.name}: expected output, actual IsOutIO={is_out} IsInIO={is_in}"
            )
        if spec.direction == "input" and not (is_in and not is_out):
            direction_errors.append(
                f"{spec.name}: expected input, actual IsOutIO={is_out} IsInIO={is_in}"
            )
    problems: list[str] = []
    if missing:
        problems.append("missing exported ports: " + ", ".join(missing))
    if width_errors:
        problems.append("width mismatch: " + "; ".join(width_errors))
    if direction_errors:
        problems.append("direction mismatch: " + "; ".join(direction_errors))
    if problems:
        raise ValueError("CounterFilter port validation failed: " + " | ".join(problems))


def bundle_schema() -> dict[str, Field]:
    """Return the flat field mapping for all 23 exported ports."""

    return {spec.name: Field(spec.name, width=spec.width) for spec in PORT_SPECS}


def validate_bundle_directions(bundle: Bundle) -> None:
    """Check the bound Bundle leaves still match the declared directions."""

    errors: list[str] = []
    for spec in PORT_SPECS:
        signal = bundle.fields[spec.name]
        is_out_fn = getattr(signal, "IsOutIO", None)
        is_in_fn = getattr(signal, "IsInIO", None)
        if not callable(is_out_fn) or not callable(is_in_fn):
            errors.append(f"{spec.name}: missing direction introspection")
            continue
        is_out = bool(is_out_fn())
        is_in = bool(is_in_fn())
        if spec.direction == "output" and not (is_out and not is_in):
            errors.append(f"{spec.name}: expected output, got IsOutIO={is_out} IsInIO={is_in}")
        if spec.direction == "input" and not (is_in and not is_out):
            errors.append(f"{spec.name}: expected input, got IsOutIO={is_out} IsInIO={is_in}")
    if errors:
        raise ValueError("CounterFilter bundle direction mismatch: " + "; ".join(errors))


def validate_bundle_widths(bundle: Bundle) -> None:
    """Re-check every bound leaf width against the declared contract."""

    errors: list[str] = []
    for spec in PORT_SPECS:
        actual = signal_width(bundle.fields[spec.name])
        if actual != spec.width:
            errors.append(f"{spec.name}: expected {spec.width}, actual {actual}")
    if errors:
        raise ValueError("CounterFilter bundle width mismatch: " + "; ".join(errors))


def validate_bundle_ownership(
    bundle: Bundle, ownership: PortOwnership | None = None
) -> PortOwnership:
    """Validate exclusive ownership of every bound input port."""

    if ownership is None:
        ownership = create_default_ownership()
    ownership.validate_complete()
    for spec in PORT_SPECS:
        if spec.name not in bundle.fields:
            raise ValueError(f"bundle is missing field {spec.name!r}")
        owner = ownership.owner_of(spec.name)
        if spec.direction == "input" and owner is None:
            raise ValueError(f"input port {spec.name!r} has no driver owner")
        if spec.direction == "output" and owner is not None:
            raise ValueError(f"output port {spec.name!r} cannot have a driver owner")
    return ownership


def bind_counterfilter_bundle(
    root: Any,
    *,
    path: str = "counterfilter",
    ownership: PortOwnership | None = None,
) -> Bundle:
    """Validate the real exported ports and return the live Toffee Bundle.

    The Bundle is bound with explicit `Field(source, width=...)` entries for all
    23 ports.  Missing fields, width mismatches, direction mismatches and invalid
    ownership raise instead of being filled with zeros.
    """

    validate_exported_ports(root)
    bundle = Bundle.bind(root, bundle_schema(), path=path)
    if tuple(bundle.keys()) != EXPECTED_PORT_NAMES:
        raise ValueError(
            "bundle field set does not match the exported port manifest: "
            f"got {tuple(bundle.keys())!r}"
        )
    validate_bundle_widths(bundle)
    validate_bundle_directions(bundle)
    validate_bundle_ownership(bundle, ownership)
    return bundle


__all__ = [
    "DEFAULT_DRIVER_OWNERS",
    "DUT_NAME",
    "EXPECTED_PORT_NAMES",
    "INPUT_PORT_NAMES",
    "OUTPUT_PORT_NAMES",
    "OwnershipConflictError",
    "PORT_SPECS",
    "PORTS_BY_NAME",
    "PortOwnership",
    "PortSpec",
    "bind_counterfilter_bundle",
    "bundle_schema",
    "create_default_ownership",
    "validate_bundle_directions",
    "validate_bundle_ownership",
    "validate_bundle_widths",
    "validate_exported_ports",
]
