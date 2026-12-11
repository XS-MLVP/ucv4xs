"""Bind the actual Picker export and arbitrate DUT input ownership."""

from dataclasses import dataclass

from toffee import Bundle

from suites.cache.l2.testbenches.l_credit2_decoupled.transactions import FIELD_WIDTHS, FLIT_WIDTH, validate_uint


@dataclass(frozen=True)
class Port:
    name: str
    direction: str
    width: int


CLOCK = Port("clock", "In", 1)
INPUTS = (
    Port("reset", "In", 1),
    Port("io_in_flitv", "In", 1),
    Port("io_in_flit", "In", FLIT_WIDTH),
    Port("io_out_ready", "In", 1),
    Port("io_state_state", "In", 2),
)
OUTPUTS = (
    Port("io_in_lcrdv", "Out", 1),
    Port("io_out_valid", "Out", 1),
    *(Port(f"io_out_bits_{name}", "Out", width) for name, width in FIELD_WIDTHS),
    Port("io_reclaimLCredit", "Out", 1),
)
PORTS = (CLOCK, *INPUTS, *OUTPUTS)
PORT_BY_NAME = {port.name: port for port in PORTS}


class LCreditBundle:
    """Explicit channel binding for one packed ingress and split egress.

    Picker scalar width zero denotes a one-bit port. Clocks belong to the
    backend. Data and control writes require an exclusive claim on this DUT
    instance, including across multiple Bundle objects.
    """

    def __init__(self, dut):
        seen = {}
        for port in PORTS:
            pin = getattr(dut, port.name, None)
            if pin is None:
                raise ValueError(f"missing required native port {port.name}")
            width = max(1, pin.mWidth)
            if width != port.width or pin.mIOType != getattr(pin, port.direction):
                raise ValueError(
                    f"native port {port.name} needs {port.direction}/{port.width}, "
                    f"got direction {pin.mIOType} and width {width}"
                )
            # Different Python wrappers can refer to the same SWIG object.
            physical = int(pin.this)
            if physical in seen:
                raise ValueError(f"native ports {seen[physical]} and {port.name} alias")
            seen[physical] = port.name
        self._bound = Bundle.bind(dut, {port.name: port.name for port in PORTS})
        self._claims = dut.__dict__.setdefault("_lc2d_input_claims", {})

    def read(self, name: str) -> int:
        return int(self._bound[name].value)

    def claim(self, owner, names):
        ports = tuple(names)
        if owner is None or not ports or len(set(ports)) != len(ports):
            raise ValueError("input claim needs an owner and distinct input ports")
        for name in ports:
            if name == CLOCK.name or PORT_BY_NAME[name].direction != "In":
                raise ValueError(f"driver cannot claim {name}")
            if name in self._claims:
                raise RuntimeError(f"native port {name} is already claimed")
        self._claims.update(dict.fromkeys(ports, owner))
        return tuple(self._bound[name] for name in ports)

    def release(self, owner) -> None:
        for name, claimant in tuple(self._claims.items()):
            if claimant is owner:
                del self._claims[name]

    def drive(self, owner, **values: int) -> None:
        for name, value in values.items():
            if name not in self._claims or self._claims[name] is not owner:
                raise RuntimeError(f"native port {name} requires its owner")
            validate_uint(value, PORT_BY_NAME[name].width, name)
        for name, value in values.items():
            # Immediate writes also support asynchronous reset and hold the
            # driven value across a later backend-owned rising edge.
            pin = self._bound[name]
            pin.AsImmWrite()
            pin.value = value
