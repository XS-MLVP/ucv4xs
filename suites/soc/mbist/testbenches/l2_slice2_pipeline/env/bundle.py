"""Bind and validate the exported L2Slice_2 physical interface.

The bundle is the only place that translates native ``XData`` handles into
named fields.  It validates the complete 35-port export, exact direction and
width, distinct native identities, and exclusive driving ownership.  Missing
fields, extra exported fields, wrong widths/directions, aliases, unknown
owners, and partial or out-of-range drive values all raise ``PortBindingError``
instead of being defaulted to zero.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import Literal

from toffee import Bundle, Field

Owner = Literal["clock", "reset", "parent", "child0", "child1"]


class PortBindingError(ValueError):
    """The native package cannot supply the declared physical interface."""


@dataclass(frozen=True)
class Port:
    """One physical export and, for inputs, its exclusive driving role."""

    width: int
    owner: Owner | None = None  # Outputs have no driving owner.

    @property
    def direction(self) -> Literal["input", "output"]:
        return "input" if self.owner is not None else "output"


_COMMAND_FIELDS = (
    "array",
    "all",
    "req",
    "writeen",
    "be",
    "addr",
    "indata",
    "readen",
    "addr_rd",
)
_ports: dict[str, Port] = {
    "clock": Port(1, "clock"),
    "reset": Port(1, "reset"),
    "mbist_ack": Port(1),
    "mbist_outdata": Port(148),
}
_ports.update({
    f"mbist_{field}": Port(width, "parent")
    for field, width in zip(
        _COMMAND_FIELDS,
        (7, 1, 1, 1, 8, 13, 148, 1, 13),
        strict=True,
    )
})
for _route, _owner, _widths in (
    (0, "child0", (6, 1, 1, 1, 8, 10, 148, 1, 10)),
    (1, "child1", (7, 1, 1, 1, 1, 13, 137, 1, 13)),
):
    _prefix = f"toNextPipeline_{_route}_"
    _ports.update({
        _prefix + _field: Port(_width)
        for _field, _width in zip(_COMMAND_FIELDS, _widths, strict=True)
    })
    _ports[_prefix + "ack"] = Port(1, _owner)
    _ports[_prefix + "outdata"] = Port(_widths[6], _owner)

PORTS = MappingProxyType(_ports)
INPUT_PORTS = MappingProxyType({
    name: port for name, port in PORTS.items() if port.owner is not None
})
OUTPUT_PORTS = MappingProxyType({
    name: port for name, port in PORTS.items() if port.owner is None
})
OWNER_CLAIMS = MappingProxyType({
    owner: tuple(name for name, port in INPUT_PORTS.items() if port.owner == owner)
    for owner in ("clock", "reset", "parent", "child0", "child1")
})


def _validate_schema() -> None:
    """Reject an internally incomplete or multiply owned interface schema."""
    if len(PORTS) != 35 or len(INPUT_PORTS) != 15 or len(OUTPUT_PORTS) != 20:
        raise PortBindingError("L2Slice_2 schema must contain 35 ports (15 in, 20 out)")
    claims = [name for names in OWNER_CLAIMS.values() for name in names]
    if len(claims) != len(set(claims)) or set(claims) != set(INPUT_PORTS):
        raise PortBindingError("Every L2Slice_2 input must have exactly one driving owner")
    if any(port.width <= 0 for port in PORTS.values()):
        raise PortBindingError("Every L2Slice_2 port needs a positive width")


_validate_schema()


def _validate_export_inventory(dut) -> None:
    """Require the native export inventory itself to match this schema."""
    try:
        xport = dut.GetXPort()
        count = xport.PortCount()
    except (AttributeError, TypeError) as error:
        raise PortBindingError("Native DUT does not expose its XPort inventory") from error
    if count != len(PORTS):
        raise PortBindingError(
            f"L2Slice_2 exports {count} ports, expected {len(PORTS)}"
        )
    try:
        keys = tuple(xport.GetKeys(raw_key=True))
    except (AttributeError, TypeError) as error:
        raise PortBindingError("Native XPort inventory cannot be enumerated") from error
    if len(keys) != len(PORTS) or set(keys) != set(PORTS):
        missing = sorted(set(PORTS) - set(keys))
        extra = sorted(set(keys) - set(PORTS))
        raise PortBindingError(
            f"Native export inventory mismatch (missing={missing}, extra={extra})"
        )


def bind_ports(dut) -> Bundle:
    """Require each named port, native direction, exact width, and unique identity."""
    _validate_export_inventory(dut)
    identities: dict[int, str] = {}
    for name, port in PORTS.items():
        try:
            signal = getattr(dut, name)
        except AttributeError as error:
            raise PortBindingError(f"Missing L2Slice_2 port {name}") from error
        is_input = port.owner is not None
        try:
            direction_matches = (
                signal.IsInIO() and not signal.IsOutIO()
                if is_input
                else signal.IsOutIO() and not signal.IsInIO()
            )
            # Picker's scalar XData uses a native width of zero.
            width = signal.W() or 1
            identity = int(signal.CSelf())
        except (AttributeError, TypeError, ValueError) as error:
            raise PortBindingError(f"{name} is not a native XData port") from error
        if not direction_matches or signal.IsBiIO():
            expected = "input" if is_input else "output"
            raise PortBindingError(f"{name} has the wrong direction (expected {expected})")
        if width != port.width:
            raise PortBindingError(f"{name} has width {width}, expected {port.width}")
        if identity in identities:
            raise PortBindingError(f"{name} aliases native port {identities[identity]}")
        identities[identity] = name

    schema = {name: Field(name, port.width) for name, port in PORTS.items()}
    bundle = Bundle.bind(dut, schema, path="L2Slice_2")
    if set(bundle) != set(PORTS):
        raise PortBindingError("Bound L2Slice_2 bundle does not match the export schema")
    return bundle


def owned_fields(owner: Owner) -> tuple[str, ...]:
    """Return the exclusive claim set for one driving role."""
    try:
        names = OWNER_CLAIMS[owner]
    except KeyError as error:
        raise PortBindingError(f"Unknown L2Slice_2 driving role {owner!r}") from error
    if not names:
        raise PortBindingError(f"Unknown L2Slice_2 driving role {owner!r}")
    return names


def validate_claim_map(claims: Mapping[str, Owner]) -> None:
    """Reject a claim map that misses a port or assigns one to multiple owners."""
    if claims.keys() != INPUT_PORTS.keys():
        missing = sorted(INPUT_PORTS.keys() - claims.keys())
        extra = sorted(claims.keys() - INPUT_PORTS.keys())
        raise PortBindingError(f"Claim map mismatch (missing={missing}, extra={extra})")
    owners_by_port: dict[str, list[str]] = {}
    for name, owner in claims.items():
        owners_by_port.setdefault(name, []).append(owner)
    conflicts = {
        name: owners for name, owners in owners_by_port.items() if len(owners) != 1
    }
    if conflicts:
        raise PortBindingError(f"Conflicting port ownership: {conflicts}")
    for name, owner in claims.items():
        if owner != INPUT_PORTS[name].owner:
            raise PortBindingError(
                f"{name} is claimed by {owner!r}, expected {INPUT_PORTS[name].owner!r}"
            )


def drive_pins(pins: Mapping, values: Mapping[str, int]) -> None:
    """Apply a complete input group before the driver's settle request."""
    if pins.keys() != values.keys():
        raise PortBindingError("Drive must supply exactly the claimed input fields")
    for name, value in values.items():
        if name not in PORTS or PORTS[name].owner is None:
            raise PortBindingError(f"{name} is not a declared L2Slice_2 input")
        if type(value) is not int or not 0 <= value < 1 << PORTS[name].width:
            raise PortBindingError(f"{name} does not fit its {PORTS[name].width}-bit input")
    for name, signal in pins.items():
        signal.ImmSet(values[name])


def input_levels(inputs, reset: int) -> dict[str, int]:
    """Encode every externally driven data and reset pin from typed levels."""
    if type(reset) is not int or reset not in (0, 1):
        raise PortBindingError("reset must be a one-bit integer level")
    levels = {
        "reset": reset,
        **{f"mbist_{name}": value for name, value in vars(inputs.parent).items()},
        **{
            f"toNextPipeline_{route}_{name}": value
            for route, child in enumerate((inputs.child0, inputs.child1))
            for name, value in vars(child).items()
        },
    }
    if levels.keys() != INPUT_PORTS.keys() - {"clock"}:
        missing = sorted(INPUT_PORTS.keys() - {"clock"} - levels.keys())
        extra = sorted(levels.keys() - INPUT_PORTS.keys())
        raise PortBindingError(f"Typed drive levels mismatch (missing={missing}, extra={extra})")
    return levels


def output_levels(outputs) -> dict[str, int | None]:
    """Encode the independently specified expected fields for comparison."""
    levels = {
        "mbist_ack": outputs.ack,
        "mbist_outdata": outputs.outdata,
        **{
            f"toNextPipeline_{route}_{name}": value
            for route, child in enumerate((outputs.child0, outputs.child1))
            for name, value in vars(child).items()
        },
    }
    if levels.keys() != OUTPUT_PORTS.keys():
        missing = sorted(OUTPUT_PORTS.keys() - levels.keys())
        extra = sorted(levels.keys() - OUTPUT_PORTS.keys())
        raise PortBindingError(f"Typed output levels mismatch (missing={missing}, extra={extra})")
    return levels


def observe_pins(bundle: Bundle) -> dict[str, int | None]:
    """Copy this instant's native pins once, retaining any reported X mask."""
    observed = {}
    for name, signal in bundle.items():
        # XData.String returns 0/1/X/Z for scalar ports and full-width hex
        # for vectors, with unknown bytes represented by question marks.
        value = signal.String()
        observed[name] = None if value in {"X", "Z"} or "?" in value else int(value, 16)
    return observed


def decode_window(frame):
    """Expose transaction-shaped values without exporting physical handles."""
    from suites.soc.mbist.testbenches.l2_slice2_pipeline.transactions import (
        ChildResponse,
        Inputs,
        Outputs,
        ParentCommand,
        WindowObservation,
    )

    pins = frame.pins

    def command(prefix):
        return ParentCommand(**{field: pins[prefix + field] for field in _COMMAND_FIELDS})

    def response(route):
        prefix = f"toNextPipeline_{route}_"
        return ChildResponse(pins[prefix + "ack"], pins[prefix + "outdata"])

    return WindowObservation(
        frame.ordinal,
        frame.edge,
        frame.timestamp,
        frame.phase,
        pins["reset"],
        Inputs(command("mbist_"), response(0), response(1)),
        Outputs(
            command("toNextPipeline_0_"),
            command("toNextPipeline_1_"),
            pins["mbist_ack"],
            pins["mbist_outdata"],
        ),
    )


def input_pins(bundle: Bundle, owner: Owner) -> dict:
    """Resolve one exclusive owner's declared fields from a bound bundle."""
    names = owned_fields(owner)
    missing = [name for name in names if name not in bundle]
    if missing:
        raise PortBindingError(f"Bound bundle is missing {owner} fields: {missing}")
    return {name: bundle[name] for name in names}


def clock_pin(bundle: Bundle):
    """Return the only clock handle after checking its exclusive ownership."""
    clock_fields = owned_fields("clock")
    if len(clock_fields) != 1 or clock_fields[0] not in bundle:
        raise PortBindingError("Bound bundle has no exclusive clock pin")
    return bundle[clock_fields[0]]


def initialize_idle_dut(dut) -> None:
    """Bootstrap the registered native DUT before any Execution owns its clock."""
    from suites.soc.mbist.testbenches.l2_slice2_pipeline.transactions import IDLE_INPUTS

    bundle = bind_ports(dut)
    clock_pin(bundle).ImmSet(0)
    dut.InitClock("clock")
    levels = input_levels(IDLE_INPUTS, 0)
    drive_pins({name: bundle[name] for name in levels}, levels)
    reset = input_pins(bundle, "reset")
    dut.RefreshComb()
    drive_pins(reset, {"reset": 1})
    dut.RefreshComb()
    clock = dut.GetXClock()
    # XClock starts with a falling half-step. Hold reset through the next
    # rising edge, then release on the following stable low half-tick.
    clock.StepHalf()
    clock.StepHalf()
    clock.StepHalf()
    if clock_pin(bundle).String() != "0":
        raise PortBindingError("L2Slice_2 bootstrap must release reset with clock low")
    drive_pins(reset, {"reset": 0})
    dut.RefreshComb()
