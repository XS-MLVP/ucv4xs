"""Bind the leaf export described by the accepted port inventory."""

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
    width: int
    owner: Owner | None = None  # Only inputs have a driving owner.


_COMMAND_FIELDS = (
    "array", "all", "req", "writeen", "be", "addr", "indata", "readen", "addr_rd",
)
_ports = {
    "clock": Port(1, "clock"),
    "reset": Port(1, "reset"),
    "mbist_ack": Port(1),
    "mbist_outdata": Port(148),
}
_ports.update({
    f"mbist_{field}": Port(width, "parent")
    for field, width in zip(_COMMAND_FIELDS, (7, 1, 1, 1, 8, 13, 148, 1, 13), strict=True)
})
for route, owner, widths in (
    (0, "child0", (6, 1, 1, 1, 8, 10, 148, 1, 10)),
    (1, "child1", (7, 1, 1, 1, 1, 13, 137, 1, 13)),
):
    prefix = f"toNextPipeline_{route}_"
    _ports.update({
        prefix + field: Port(width)
        for field, width in zip(_COMMAND_FIELDS, widths, strict=True)
    })
    _ports[prefix + "ack"] = Port(1, owner)
    _ports[prefix + "outdata"] = Port(widths[6], owner)
PORTS = MappingProxyType(_ports)


def bind_ports(dut) -> Bundle:
    """Require each named port, its native direction and its exact width."""
    identities = {}
    for name, port in PORTS.items():
        try:
            signal = getattr(dut, name)
        except AttributeError as error:
            raise PortBindingError(f"Missing L2Slice_2 port {name}") from error
        is_input = port.owner is not None
        try:
            direction_matches = (
                signal.IsInIO() and not signal.IsOutIO()
                if is_input else signal.IsOutIO() and not signal.IsInIO()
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
    return Bundle.bind(dut, schema, path="L2Slice_2")


def owned_fields(owner: Owner) -> tuple[str, ...]:
    """Return the exclusive claim set for a single driving role."""
    names = tuple(name for name, port in PORTS.items() if port.owner == owner)
    if not names:
        raise PortBindingError(f"Unknown L2Slice_2 driving role {owner!r}")
    return names


def drive_pins(pins: Mapping, values: Mapping[str, int]) -> None:
    """Apply a complete input group before the driver's settle request."""
    if values.keys() != pins.keys():
        raise PortBindingError("Drive must supply exactly the claimed input fields")
    for name, value in values.items():
        if type(value) is not int or not 0 <= value < 1 << PORTS[name].width:
            raise PortBindingError(f"{name} does not fit its {PORTS[name].width}-bit input")
    for name, signal in pins.items():
        signal.ImmSet(values[name])


def input_levels(inputs, reset: int) -> dict[str, int]:
    """Encode every externally driven data and reset pin from typed levels."""
    return {
        "reset": reset,
        **{f"mbist_{name}": value for name, value in vars(inputs.parent).items()},
        **{
            f"toNextPipeline_{route}_{name}": value
            for route, child in enumerate((inputs.child0, inputs.child1))
            for name, value in vars(child).items()
        },
    }


def output_levels(outputs) -> dict[str, int | None]:
    """Encode the independently specified expected fields for comparison."""
    return {
        "mbist_ack": outputs.ack,
        "mbist_outdata": outputs.outdata,
        **{
            f"toNextPipeline_{route}_{name}": value
            for route, child in enumerate((outputs.child0, outputs.child1))
            for name, value in vars(child).items()
        },
    }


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
        ChildResponse, Inputs, Outputs, ParentCommand, WindowObservation,
    )

    pins = frame.pins

    def command(prefix):
        return ParentCommand(**{field: pins[prefix + field] for field in _COMMAND_FIELDS})

    def response(route):
        prefix = f"toNextPipeline_{route}_"
        return ChildResponse(pins[prefix + "ack"], pins[prefix + "outdata"])

    return WindowObservation(
        frame.ordinal, frame.edge, frame.timestamp, frame.phase, pins["reset"],
        Inputs(command("mbist_"), response(0), response(1)),
        Outputs(
            command("toNextPipeline_0_"), command("toNextPipeline_1_"),
            pins["mbist_ack"], pins["mbist_outdata"],
        ),
    )


def input_pins(bundle: Bundle, owner: Owner) -> dict:
    return {name: bundle[name] for name in owned_fields(owner)}


def clock_pin(bundle: Bundle):
    return bundle["clock"]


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
