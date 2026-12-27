"""Exact binding for the 17 public ports of the generated PrefetchController."""

from dataclasses import dataclass

from toffee import Bundle

from suites.cache.l2.testbenches.prefetch_controller.transactions import DEGREE_NAMES


@dataclass(frozen=True)
class Port:
    field: str
    pin: str
    width: int
    direction: str


PORTS = (
    Port("clock", "clock", 1, "input"),
    Port("reset", "reset", 1, "input"),
    Port("training", "io_isDemandTrain", 1, "input"),
    *(
        port
        for lane in range(4)
        for port in (
            Port(f"valid_{lane}", f"io_pfFeedbackVec_{lane}_dataRefill_valid", 1, "input"),
            Port(f"latency_{lane}", f"io_pfFeedbackVec_{lane}_dataRefill_bits_latency", 16, "input"),
        )
    ),
    *(Port(name, f"io_l2PfFbCtrl_{name}Degree", 2, "output") for name in DEGREE_NAMES),
)
FIELDS = {port.field: port for port in PORTS}
INPUT_FIELDS = tuple(port.field for port in PORTS if port.direction == "input" and port.field != "clock")


class PrefetchBundle:
    """Validate the full Picker XPort, then allow one claim per writable field."""

    def __init__(self, dut):
        if getattr(dut, "_prefetch_bundle_bound", False):
            raise RuntimeError("PrefetchController already has a bound bundle")
        native = dut.GetXPort()
        expected = {port.pin for port in PORTS}
        exported = set(native.GetKeys())
        if exported != expected or native.PortCount() != len(PORTS):
            raise ValueError(
                f"PrefetchController port set mismatch: missing {sorted(expected - exported)}, "
                f"unexpected {sorted(exported - expected)} (count {native.PortCount()})"
            )

        bound = Bundle.bind(dut, {port.field: port.pin for port in PORTS}, path="prefetch_controller")
        addresses = set()
        for port in PORTS:
            pin = getattr(bound, port.field)
            if pin is None:
                raise ValueError(f"missing pin handle: {port.pin}")
            # Picker uses zero for XData scalar storage, which is one RTL bit.
            width = pin.W() or 1
            if width != port.width:
                raise ValueError(f"{port.pin}: expected width {port.width}, got {width}")
            direction = pin.In if port.direction == "input" else pin.Out
            if pin.mIOType != direction:
                raise ValueError(f"{port.pin}: expected {port.direction} direction, got {pin.mIOType}")
            address = int(pin.this)
            if address in addresses:
                raise ValueError(f"{port.pin}: duplicate native pin handle")
            addresses.add(address)

        self._bound = bound
        self._dut = dut
        self._owners = {}
        dut._prefetch_bundle_bound = True

    def claim(self, owner, *fields):
        if owner is None or not fields or len(set(fields)) != len(fields):
            raise ValueError("claim requires one owner and distinct input fields")
        for field in fields:
            if field not in FIELDS or FIELDS[field].direction != "input":
                raise ValueError(f"cannot claim non-input field {field!r}")
            if field in self._owners:
                raise RuntimeError(f"claim conflict on {field!r}")
        self._owners.update(dict.fromkeys(fields, owner))

    def attach_clock(self, owner):
        self.claim(owner, "clock")
        self._dut.InitClock(FIELDS["clock"].pin)

    def drive_signals(self, owner, *fields):
        signals = []
        for field in fields:
            if field == "clock" or self._owners.get(field) is not owner or owner is None:
                raise RuntimeError(f"no data-drive ownership of {field!r}")
            signals.append(getattr(self._bound, field))
        return tuple(signals)

    def write(self, owner, **values):
        signals = self.drive_signals(owner, *values)
        for field, value in values.items():
            if not isinstance(value, int) or not 0 <= value < 1 << FIELDS[field].width:
                raise ValueError(f"{field}: value {value!r} does not fit {FIELDS[field].width} bits")
        for pin, value in zip(signals, values.values(), strict=True):
            pin.ImmSet(value)

    def read(self, *fields):
        values = []
        for field in fields:
            pin = getattr(self._bound, field)
            if pin.XMask():
                raise ValueError(f"{FIELDS[field].pin}: cannot sample unknown or high-impedance bits")
            values.append(pin.value)
        return tuple(values)
