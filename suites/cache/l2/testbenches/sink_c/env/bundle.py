"""Checked binding and write ownership for the registered SinkC leaf."""

from toffee import Bundle

from .coverage_snapshot import C_FIELDS, MSHR_FIELDS, PIN_WIDTHS, Pins


C_INPUTS = frozenset({"io_c_valid", *(f"io_c_bits_{field}" for field in C_FIELDS)})
MSHR_INPUTS = frozenset(f"io_msInfo_{lane}_{field}" for lane in range(16) for field in MSHR_FIELDS)
DRIVE_PINS = C_INPUTS | MSHR_INPUTS | {"reset", "io_task_ready"}
INPUT_PINS = DRIVE_PINS | {"clock"}


class SinkCPorts:
    """Bind actual Picker pins to a Toffee Bundle. The clock is backend-owned."""

    def __init__(self, dut):
        port = dut.GetXPort()
        names = set(port.GetKeys())
        expected = set(PIN_WIDTHS)
        if names != expected:
            raise ValueError(
                f"SinkC export: missing fields {sorted(expected - names)}, "
                f"unexpected fields {sorted(names - expected)}"
            )

        pins = {}
        seen = {}
        for name, width in PIN_WIDTHS.items():
            pin = getattr(dut, name, None)
            if pin is None:
                raise ValueError(f"SinkC wrapper missing field {name}")
            # XPort can return a separate proxy. Use Picker's exported handle
            # consistently for samples and writes, as in the native bootstrap.
            identity = int(pin.this)
            if identity in seen:
                raise ValueError(f"duplicate binding: {seen[identity]} and {name}")
            seen[identity] = name
            measured = pin.mWidth or 1  # Picker encodes a scalar as XData(0, ...).
            wants_input = name in INPUT_PINS
            if measured != width:
                raise ValueError(f"{name}: expected width {width}, got {measured}")
            if (bool(pin.IsInIO()), bool(pin.IsOutIO())) != (wants_input, not wants_input):
                raise ValueError(f"{name}: expected DUT {'input' if wants_input else 'output'}")
            pins[name] = pin

        self.bundle = Bundle(pins, path="sink_c")
        self._claims = {}

    def claim(self, owner, fields):
        names = tuple(fields)
        if len(names) != len(set(names)):
            raise ValueError(f"{owner}: duplicate drive field")
        for name in names:
            if name not in DRIVE_PINS:
                raise ValueError(f"{owner}: {name} is not a driveable SinkC field")
            if name in self._claims:
                raise ValueError(f"claim conflict on {name}: {self._claims[name]} vs {owner}")
        self._claims.update(dict.fromkeys(names, owner))

    def drive(self, owner, values):
        for name, value in values.items():
            if name not in self._claims or self._claims[name] is not owner:
                raise ValueError(f"{owner}: no drive claim for {name}")
            if not isinstance(value, int) or not 0 <= value < 1 << PIN_WIDTHS[name]:
                raise ValueError(f"{name}: invalid drive value {value!r}")
        for name, value in values.items():
            self.bundle[name].AsImmWrite().value = value

    def capture(self):
        return Pins.capture(lambda name: self.bundle[name].value)
