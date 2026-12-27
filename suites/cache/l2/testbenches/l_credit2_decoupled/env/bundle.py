"""Bind the real Picker export and arbitrate DUT input ownership."""

from dataclasses import dataclass

from toffee import Bundle

from suites.cache.l2.testbenches.l_credit2_decoupled.coverage import OUTPUT_FIELDS as COVERAGE_OUTPUT_FIELDS
from suites.cache.l2.testbenches.l_credit2_decoupled.transactions import FIELD_WIDTHS, FLIT_WIDTH, OUTPUT_FIELDS


@dataclass(frozen=True)
class Port:
    """One physical boundary port required by the leaf environment."""

    name: str
    direction: str
    width: int


if OUTPUT_FIELDS != COVERAGE_OUTPUT_FIELDS:
    raise RuntimeError("transaction field order differs from the coverage order")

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
INPUT_NAMES = tuple(port.name for port in INPUTS)

if len(PORT_BY_NAME) != len(PORTS):
    raise RuntimeError("bundle port table contains duplicate names")


class LCreditBundle:
    """Explicit channel binding with one owner per writable native input.

    Picker represents a scalar as width zero, so width one is checked as
    ``max(1, pin.mWidth)``.  Claims live on the DUT object, which makes two
    independent Bundle wrappers contend for the same physical pins.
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
            physical = int(pin.this)
            if physical in seen:
                raise ValueError(f"native ports {seen[physical]} and {port.name} alias")
            seen[physical] = port.name
        self._bound = Bundle.bind(dut, {port.name: port.name for port in PORTS})
        registry = dut.__dict__.setdefault("_lc2d_input_claims", {})
        if not isinstance(registry, dict):
            raise RuntimeError("native DUT has an invalid LCredit input claim registry")
        self._claims = registry

    def read(self, name: str) -> int:
        """Read one complete physical boundary port as an unsigned integer."""
        if name not in PORT_BY_NAME:
            raise ValueError(f"unknown native port {name}")
        return int(self._bound[name].value)

    def claim(self, owner, names):
        """Exclusively claim distinct writable inputs and return their pins."""
        ports = tuple(names)
        if owner is None or not ports or len(set(ports)) != len(ports):
            raise ValueError("input claim needs an owner and distinct input ports")
        for name in ports:
            if name not in PORT_BY_NAME:
                raise ValueError(f"unknown native port {name}")
            port = PORT_BY_NAME[name]
            if port is CLOCK or port.direction != "In":
                raise ValueError(f"driver cannot claim {name}")
            if name in self._claims:
                raise RuntimeError(f"native port {name} is already claimed")
        self._claims.update(dict.fromkeys(ports, owner))
        return tuple(self._bound[name] for name in ports)

    def release(self, owner) -> None:
        """Release every input held by the exact owner object."""
        if owner is None:
            raise ValueError("input release needs an owner")
        for name, claimant in tuple(self._claims.items()):
            if claimant is owner:
                del self._claims[name]

    def drive(self, owner, **values: int) -> None:
        """Validate one complete write before touching any native pin."""
        for name, value in values.items():
            if name not in PORT_BY_NAME:
                raise ValueError(f"unknown native port {name}")
            port = PORT_BY_NAME[name]
            if port is CLOCK or port.direction != "In":
                raise ValueError(f"native port {name} is not writable")
            if self._claims.get(name) is not owner:
                raise RuntimeError(f"native port {name} requires its owner")
            if type(value) is not int or not 0 <= value < (1 << port.width):
                raise ValueError(
                    f"native port {name} requires an unsigned {port.width}-bit integer"
                )
        for name, value in values.items():
            pin = self._bound[name]
            pin.AsImmWrite()
            pin.value = value
