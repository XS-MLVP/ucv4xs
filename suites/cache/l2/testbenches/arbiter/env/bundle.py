"""Strict CK-BIND mapping for the generated Arbiter16_CHIDAT export."""

from toffee import Bundle, Field

from suites.cache.l2.testbenches.arbiter.coverage import FIELD_WIDTHS, LANES


_CHANNEL_FIELDS = (("ready", 1), ("valid", 1), *FIELD_WIDTHS)


def _channel(prefix, *, ingress):
    schema = {}
    pins = []
    for field, width in _CHANNEL_FIELDS:
        name = f"{prefix}_{field}" if field in ("ready", "valid") else f"{prefix}_bits_{field}"
        schema[field] = Field(name, width=width)
        pins.append((name, width, ingress == (field != "ready")))
    return schema, pins


def _validate_ports(dut, pins):
    ports = dut.GetXPort()
    keys = tuple(ports.GetKeys())
    expected = {name for name, _, _ in pins}
    if len(expected) != len(pins):
        raise ValueError("arbiter Bundle schema has duplicate pin names")
    if len(keys) != len(set(keys)) or len(keys) != ports.PortCount():
        raise ValueError("native XPort has a duplicate or inconsistent pin inventory")
    missing = sorted(expected.difference(keys))
    extra = sorted(set(keys).difference(expected))
    if missing or extra:
        raise ValueError(f"native XPort names differ: missing={missing}, extra={extra}")

    seen_signals = {}
    seen_storage = {}
    inputs = []
    for name, width, is_input in pins:
        pin = getattr(dut, name, None)
        if pin is None:
            raise ValueError(f"missing native Python field {name}")
        identity = int(pin.CSelf())
        if identity == 0 or identity != int(ports.Get(name).CSelf()):
            raise ValueError(f"native Python field {name} disagrees with its XPort binding")
        if identity in seen_signals:
            raise ValueError(f"aliased native signals: {seen_signals[identity]} and {name}")
        seen_signals[identity] = name
        storage = int(dut.dut.NativeSignalAddr(name) or 0)
        if storage == 0:
            raise ValueError(f"missing native storage for {name}")
        if storage in seen_storage:
            raise ValueError(f"aliased native storage: {seen_storage[storage]} and {name}")
        seen_storage[storage] = name
        actual_width = pin.W() or 1  # XData uses zero for scalar RTL ports.
        if actual_width != width:
            raise ValueError(f"{name} width mismatch: expected {width}, actual {actual_width}")
        if (pin.IsInIO(), pin.IsOutIO(), pin.IsBiIO()) != (is_input, not is_input, False):
            direction = "input" if is_input else "output"
            raise ValueError(f"{name} direction mismatch: expected DUT {direction}")
        if is_input:
            inputs.append(pin)
    return tuple(inputs)


class ArbiterBinding:
    """Seventeen channel Bundles and their validated writable leaves."""

    def __init__(self, dut):
        channels = [_channel(f"io_in_{lane}", ingress=True) for lane in LANES]
        out_schema, out_pins = _channel("io_out", ingress=False)
        pins = [pin for _, channel_pins in channels for pin in channel_pins] + out_pins
        self.inputs = _validate_ports(dut, pins)
        self.bundle = Bundle.bind(
            dut,
            {"ingress": tuple(schema for schema, _ in channels), "egress": out_schema},
            path="arbiter",
        )
