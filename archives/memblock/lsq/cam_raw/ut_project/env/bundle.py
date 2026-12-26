"""Strict port mapping and unique ownership for the LqPAddrModule_1 DUT.

The generated top exports 3 write ports, 2 combinational query ports and
2 x 56 single-bit mask outputs.  This module binds those real exported pins
through Toffee `Bundle` objects, verifies every field's direction and width
against the generated native wrapper, and records exactly one owner per pin.

Missing fields, unmapped exported pins, direction/width mismatches and claim
conflicts raise explicit errors; nothing is silently zero-filled.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterable

from toffee import Bundle, Field
from toffee.signals import signal_width


NUM_ENTRIES = 56
NUM_WRITE_PORTS = 3
NUM_QUERY_PORTS = 2
WADDR_WIDTH = 6
KEY_WIDTH = 24
MASK_WIDTH = 1


class PortMapError(ValueError):
    """The exported DUT pins do not match the required contract mapping."""


class PortClaimConflict(RuntimeError):
    """One physical pin was claimed by two owners or the same owner twice."""


@dataclass(frozen=True)
class PortSpec:
    """One expected physical pin: name, direction, width and owning role."""

    pin: str
    direction: str
    width: int
    owner: str


@dataclass
class BoundPorts:
    """Bound Toffee Bundles plus the verified ownership table."""

    clock: Any
    write_ports: tuple[Bundle, ...]
    query_ports: tuple[Bundle, ...]
    masks: tuple[Bundle, ...]
    root: Bundle
    ownership: "PortOwnership"

    def write_leaf_signals(self, port: int) -> tuple[Any, ...]:
        return tuple(signal for _, signal in self.write_ports[port].leaves())

    def query_leaf_signals(self, port: int) -> tuple[Any, ...]:
        return tuple(signal for _, signal in self.query_ports[port].leaves())

    def mask_signals(self, port: int) -> tuple[Any, ...]:
        return tuple(self.masks[port]["slots"])

    def sample_masks(self) -> tuple[tuple[int, ...], tuple[int, ...]]:
        """Capture both 56-bit mask vectors as immutable Python integer tuples."""
        result = []
        for port in range(NUM_QUERY_PORTS):
            bundle_value = self.root["masks"][port].sample()
            slots = bundle_value["slots"]
            result.append(tuple(slot.as_int() if hasattr(slot, "as_int") else int(slot.value) for slot in slots))
        return result[0], result[1]


class PortOwnership:
    """Track exactly one owner per physical DUT pin and reject conflicts."""

    def __init__(self) -> None:
        self._claims: dict[str, PortSpec] = {}
        self._owner_pins: dict[str, list[str]] = {}

    def claim(self, spec: PortSpec) -> None:
        existing = self._claims.get(spec.pin)
        if existing is not None:
            raise PortClaimConflict(
                f"pin {spec.pin!r} already claimed by {existing.owner!r}; "
                f"second claim from {spec.owner!r} rejected"
            )
        self._claims[spec.pin] = spec
        self._owner_pins.setdefault(spec.owner, []).append(spec.pin)

    def owner_of(self, pin: str) -> str:
        try:
            return self._claims[pin].owner
        except KeyError as error:
            raise PortMapError(f"pin {pin!r} has no registered owner") from error

    def pins_for(self, owner: str) -> tuple[str, ...]:
        return tuple(self._owner_pins.get(owner, ()))

    def specs(self) -> tuple[PortSpec, ...]:
        return tuple(self._claims.values())

    def __len__(self) -> int:
        return len(self._claims)


def _is_exported_pin(value: Any) -> bool:
    return all(
        callable(getattr(value, name, None))
        for name in ("W", "U", "IsOutIO")
    )


def _exported_pins(dut: Any) -> dict[str, Any]:
    """Enumerate actual native XData pins exported by the generated wrapper."""
    pins: dict[str, Any] = {}
    for name in dir(dut):
        if name.startswith("_"):
            continue
        try:
            value = getattr(dut, name)
        except Exception:
            continue
        if _is_exported_pin(value):
            pins[name] = value
    return pins


def _expected_specs() -> list[PortSpec]:
    specs = [PortSpec("clock", "in", 1, "execution.clock")]
    for port in range(NUM_WRITE_PORTS):
        owner = f"write_port[{port}]"
        specs.extend([
            PortSpec(f"io_wen_{port}", "in", 1, owner),
            PortSpec(f"io_waddr_{port}", "in", WADDR_WIDTH, owner),
            PortSpec(f"io_wdata_{port}", "in", KEY_WIDTH, owner),
        ])
    for port in range(NUM_QUERY_PORTS):
        owner = f"query_port[{port}]"
        specs.extend([
            PortSpec(f"io_violationMdata_{port}", "in", KEY_WIDTH, owner),
            PortSpec(f"io_violationCheckLine_{port}", "in", 1, owner),
        ])
    for port in range(NUM_QUERY_PORTS):
        for slot in range(NUM_ENTRIES):
            specs.append(PortSpec(
                f"io_violationMmask_{port}_{slot}", "out", MASK_WIDTH,
                "output_monitor",
            ))
    return specs


def _build_schema(specs: list[PortSpec]) -> dict[str, Any]:
    by_pin = {spec.pin: spec for spec in specs}

    def field(pin: str) -> Field:
        spec = by_pin[pin]
        return Field(pin, spec.width)

    schema: dict[str, Any] = {"clock": field("clock")}
    schema["write_ports"] = tuple(
        {
            "wen": field(f"io_wen_{port}"),
            "waddr": field(f"io_waddr_{port}"),
            "wdata": field(f"io_wdata_{port}"),
        }
        for port in range(NUM_WRITE_PORTS)
    )
    schema["query_ports"] = tuple(
        {
            "mdata": field(f"io_violationMdata_{port}"),
            "check_line": field(f"io_violationCheckLine_{port}"),
        }
        for port in range(NUM_QUERY_PORTS)
    )
    schema["masks"] = tuple(
        {
            "slots": tuple(
                field(f"io_violationMmask_{port}_{slot}")
                for slot in range(NUM_ENTRIES)
            )
        }
        for port in range(NUM_QUERY_PORTS)
    )
    return schema


def validate_exported_ports(dut: Any, specs: Iterable[PortSpec]) -> PortOwnership:
    """Check missing/extra pins, direction and width against the real wrapper."""
    expected = {spec.pin: spec for spec in specs}
    actual = _exported_pins(dut)
    missing = sorted(set(expected) - set(actual))
    if missing:
        raise PortMapError(
            "required DUT pins are missing from the exported wrapper: "
            + ", ".join(missing[:12])
        )
    extra = sorted(set(actual) - set(expected))
    if extra:
        raise PortMapError(
            "unmapped exported DUT pins are not allowed: " + ", ".join(extra[:12])
        )
    ownership = PortOwnership()
    for pin, spec in expected.items():
        signal = actual[pin]
        is_output = bool(signal.IsOutIO())
        actual_direction = "out" if is_output else "in"
        if actual_direction != spec.direction:
            raise PortMapError(
                f"pin {pin!r} direction mismatch: expected={spec.direction}, "
                f"actual={actual_direction}"
            )
        actual_width = signal_width(signal)
        if actual_width != spec.width:
            raise PortMapError(
                f"pin {pin!r} width mismatch: expected={spec.width}, "
                f"actual={actual_width}"
            )
        ownership.claim(spec)
    return ownership


def bind_dut_ports(dut: Any) -> BoundPorts:
    """Validate and bind all real DUT pins through Toffee Bundle.

    The returned Bundles are the only handle drivers and monitors use for
    physical pin access; each input pin belongs to exactly one owner.
    """
    specs = _expected_specs()
    ownership = validate_exported_ports(dut, specs)
    # Generated input pins default to rise-write scheduling, which would delay
    # a value driven on the falling phase until after the next rising-edge
    # sample.  Immediate input writes make the setup/hold window deterministic:
    # values driven at FallingStable are sampled at the following rising edge.
    for spec in specs:
        if spec.direction != "in" or spec.pin == "clock":
            continue
        signal = getattr(dut, spec.pin)
        as_imm = getattr(signal, "AsImmWrite", None)
        if callable(as_imm):
            as_imm()
    root = Bundle.bind(dut, _build_schema(specs), path="LqPAddrModule_1")
    # Bind-time field count check: the Bundle tree must contain every expected
    # leaf exactly once (no silent omissions or extra alias fields).
    bound_leaves = [name for name, _ in root.leaves()]
    if len(bound_leaves) != len(set(bound_leaves)):
        raise PortMapError("duplicate Bundle leaf path after binding")
    if len(bound_leaves) != len(specs):
        raise PortMapError(
            f"Bundle leaf count mismatch: expected={len(specs)}, "
            f"bound={len(bound_leaves)}"
        )
    return BoundPorts(
        clock=root["clock"],
        write_ports=tuple(root["write_ports"]),
        query_ports=tuple(root["query_ports"]),
        masks=tuple(root["masks"]),
        root=root,
        ownership=ownership,
    )
