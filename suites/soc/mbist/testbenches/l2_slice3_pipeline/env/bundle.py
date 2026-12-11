"""Bind the checked public port inventory of the native L2Slice_3 export."""

from types import MappingProxyType

from toffee import Bundle


def _channel(prefix, command_is_input, *, addr, be, data):
    command = (
        ("array", 7), ("all", 1), ("req", 1), ("writeen", 1),
        ("be", be), ("addr", addr), ("indata", data), ("readen", 1),
        ("addr_rd", addr),
    )
    return {
        **{prefix + name: (command_is_input, width) for name, width in command},
        prefix + "ack": (not command_is_input, 1),
        prefix + "outdata": (not command_is_input, data),
    }


# Independently reviewed against inputs/rtl2spec/evidence/ports.csv.
PORTS = MappingProxyType({
    "clock": (True, 1),
    "reset": (True, 1),
    **_channel("mbist_", True, addr=13, be=8, data=148),
    **_channel("toNextPipeline_0_", False, addr=10, be=8, data=148),
    **_channel("toNextPipeline_1_", False, addr=13, be=1, data=137),
})
DRIVEN = tuple(name for name, (is_input, _) in PORTS.items()
               if is_input and name != "clock")
OUTPUTS = tuple(name for name, (is_input, _) in PORTS.items() if not is_input)


def bind_ports(dut):
    """Reject export drift before binding, including SWIG aliases and pin metadata."""
    exported = set(dut.xport.GetKeys())
    missing = PORTS.keys() - exported
    unexpected = exported - PORTS.keys()
    if missing or unexpected:
        raise ValueError(f"Slice 3 native ports: missing={sorted(missing)}, unexpected={sorted(unexpected)}")

    owners = {}
    for name, (is_input, width) in PORTS.items():
        pin = getattr(dut, name, None)
        if pin is None:
            raise ValueError(f"Missing native field {name}")
        address = pin.CSelf()
        if address in owners:
            raise ValueError(f"Duplicate native pin: {owners[address]} and {name}")
        owners[address] = name
        if address != dut.xport.Get(name).CSelf():
            raise ValueError(f"{name} attribute does not bind its XPort field")
        direction = pin.In if is_input else pin.Out
        if pin.mIOType != direction:
            raise ValueError(f"{name} direction: expected {direction}, observed {pin.mIOType}")
        # Picker represents a scalar with mWidth=0.
        if max(1, pin.mWidth) != width:
            raise ValueError(f"{name} width: expected {width}, observed {pin.mWidth}")

    return Bundle.bind(dut, {name: name for name in PORTS}, path="slice3")


def driver_pins(bundle):
    """Return the unique non-clock input set for the transaction driver."""
    return tuple(bundle[name] for name in DRIVEN)
