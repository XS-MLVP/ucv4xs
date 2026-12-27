"""Bind the fixed native DUT export and own its input claims."""

from types import MappingProxyType

from toffee import Bundle

from suites.soc.mbist.testbenches.mbist_pipe_l2_prefetcher.coverage import COMMAND, LANES, LANE_FIELDS, PORTS, WIDTHS


COMMAND_WIDTHS = MappingProxyType(dict(zip(COMMAND, (1, 1, 5, 1, 1, 9, 9, 64, 256), strict=True)))
RETURN_INPUTS = tuple(f"toSRAM_{lane}_rdata" for lane in LANES)


def _port_layout():
    layout = {
        "clock": (1, "input"),
        "reset": (1, "input"),
        **{name: (width, "input") for name, width in COMMAND_WIDTHS.items()},
        "mbist_ack": (1, "output"),
        "mbist_outdata": (256, "output"),
    }
    for lane, (addr, data, mask, array) in zip(LANES, WIDTHS, strict=True):
        widths = (addr, addr, data, mask, 1, 1, data, 1, 1, array)
        for field, width in zip(LANE_FIELDS, widths, strict=True):
            layout[f"toSRAM_{lane}_{field}"] = (width, "input" if field == "rdata" else "output")
    return MappingProxyType(layout)


PORT_LAYOUT = _port_layout()


class MbistBundle:
    """Bind all native XData pins to the reviewed ports.csv layout.

    Reuse native XPort identity and direction metadata for this generated
    flat interface. All target bindings retain their physical lane number.
    A fixture creates one bundle per DUT and assigns clock ownership to
    the backend and the remaining inputs to the transaction driver.
    """

    def __init__(self, dut, *, expected_layout=PORT_LAYOUT):
        if expected_layout.keys() != PORT_LAYOUT.keys():
            raise ValueError("expected port set differs from the registered interface")
        xport = dut.GetXPort()
        actual_names = set(xport.GetKeys())
        missing = expected_layout.keys() - actual_names
        unexpected = actual_names - expected_layout.keys()
        if missing or unexpected:
            raise ValueError(f"native port set mismatch: missing={sorted(missing)}, "
                             f"unexpected={sorted(unexpected)}")
        missing_attributes = [name for name in PORTS if getattr(dut, name, None) is None]
        if missing_attributes:
            raise ValueError(f"missing exported pins: {missing_attributes}")
        bundle = Bundle.bind(dut, {name: name for name in PORTS}, path="mbist")
        pins = {}
        identities = {}
        for name in PORTS:
            width, direction = expected_layout[name]
            pin = getattr(bundle, name, None)
            if pin is None:
                raise ValueError(f"missing exported pin {name}")
            port_pin = xport.Get(name)
            identity = pin.CSelf()
            if identity != port_pin.CSelf() or identity in identities:
                raise ValueError(f"native port identity mismatch for {name}: "
                                 f"alias={identities.get(identity)}")
            actual_width = pin.W() or 1  # XData encodes scalar width as zero.
            actual_direction = (pin.IsInIO(), pin.IsOutIO(), pin.IsBiIO())
            expected_direction = (direction == "input", direction == "output", False)
            if actual_width != width or actual_direction != expected_direction:
                raise ValueError(f"native port shape mismatch for {name}: expected "
                                 f"{direction}[{width}], got {actual_direction}[{actual_width}]")
            pins[name] = pin
            identities[identity] = name
        self._bundle = bundle
        self._pins = MappingProxyType(pins)
        self._owners = {}

    def claim(self, owner, names):
        """Reserve a set of input pins atomically for one writer."""
        names = tuple(names)
        if len(names) != len(set(names)):
            raise ValueError(f"duplicate drive in {owner} claim: {names}")
        for name in names:
            if name not in self._pins:
                raise ValueError(f"unknown drive port {name}")
            if PORT_LAYOUT[name][1] != "input":
                raise ValueError(f"cannot drive output {name}")
            if name in self._owners:
                raise ValueError(f"claim conflict for {name}: {self._owners[name]} vs {owner}")
        self._owners.update(dict.fromkeys(names, owner))
        return MappingProxyType({name: self._pins[name] for name in names})

    def assert_all_inputs_claimed(self):
        unclaimed = [name for name, (_, direction) in PORT_LAYOUT.items()
                     if direction == "input" and name not in self._owners]
        if unclaimed:
            raise ValueError(f"unclaimed input ports: {unclaimed}")
