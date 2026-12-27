"""Strict binding and write ownership for the generated SinkA XPort."""

from contextlib import contextmanager
from dataclasses import dataclass
from types import MappingProxyType

from toffee import Bundle, as_xdata


@dataclass(frozen=True)
class Port:
    name: str
    width: int
    direction: str


def _channel(prefix, inputs, outputs):
    return MappingProxyType({
        field: Port(f"{prefix}{field}", width, direction)
        for direction, fields in (("input", inputs), ("output", outputs))
        for field, width in fields.items()
    })


# Widths are physical RTL widths, including one bit for a scalar.
CHANNELS = MappingProxyType({
    "a": _channel("io_a_", {
        "valid": 1, "bits_opcode": 4, "bits_param": 3, "bits_size": 3,
        "bits_source": 8, "bits_address": 48, "bits_user_reqSource": 5,
        "bits_user_alias": 2, "bits_user_vaddr": 44, "bits_user_needHint": 1,
        "bits_echo_isKeyword": 1, "bits_corrupt": 1,
    }, {"ready": 1}),
    "prefetch": _channel("io_prefetchReq_", {
        "valid": 1, "bits_tag": 32, "bits_set": 10, "bits_vaddr": 44,
        "bits_needT": 1, "bits_source": 8, "bits_pfSource": 5,
        "bits_cdpPfDepth": 2,
    }, {"ready": 1}),
    "task": _channel("io_task_", {"ready": 1}, {
        "valid": 1, "bits_set": 10, "bits_tag": 30, "bits_off": 6,
        "bits_alias": 2, "bits_vaddr": 44, "bits_isKeyword": 1,
        "bits_opcode": 4, "bits_param": 3, "bits_size": 3,
        "bits_sourceId": 8, "bits_corrupt": 1, "bits_fromL2pft": 1,
        "bits_needHint": 1, "bits_cdpPfDepth": 2, "bits_reqSource": 5,
    }),
})
PORTS = tuple(port for channel in CHANNELS.values() for port in channel.values())
INPUT_PORTS = MappingProxyType({port.name: port for port in PORTS if port.direction == "input"})


class SinkABundle:
    """Bind the existing XPort and grant all inputs to one writer at a time."""

    @classmethod
    def bind(cls, dut):
        """Share a single ownership domain for the lifetime of the native instance."""
        bundle = getattr(dut, "_sink_a_bundle", None)
        if bundle is None:
            bundle = cls(dut.GetXPort())
            dut._sink_a_bundle = bundle
        return bundle

    def __init__(self, xport):
        expected = {port.name for port in PORTS}
        exported = set(xport.GetKeys())
        missing = expected - exported
        if missing:
            raise ValueError(f"missing SinkA ports: {sorted(missing)}")
        extra = exported - expected
        if extra:
            raise ValueError(f"unexpected SinkA ports: {sorted(extra)}")

        native_signals = {}
        bound_sources = {}
        for port in PORTS:
            native = xport.Get(port.name)
            if native is None:
                raise ValueError(f"{port.name}: no native signal returned")
            self._validate_signal(port, as_xdata(native))
            native_name = getattr(native, "mName", "")
            source = ("name", native_name) if native_name else ("object", id(native))
            if source in bound_sources:
                raise ValueError(
                    f"duplicate SinkA port binding: {port.name} reuses {bound_sources[source]}"
                )
            bound_sources[source] = port.name
            native_signals[port.name] = native
        self._binding = Bundle.bind(native_signals, {
            channel: {field: port.name for field, port in fields.items()}
            for channel, fields in CHANNELS.items()
        }, path="sink_a")
        self._signals = {}
        self._claim = None
        for channel, fields in CHANNELS.items():
            for field, port in fields.items():
                signal = as_xdata(self._binding[channel][field])
                self._validate_signal(port, signal)
                self._signals[port.name] = signal

    @staticmethod
    def _validate_signal(port, signal):
        native_width = signal.W()
        # Picker uses XData(0, direction) for scalar RTL ports.
        width = 1 if native_width == 0 else native_width
        if width != port.width:
            raise ValueError(f"{port.name}: width {width}, expected {port.width}")
        if signal.IsBiIO() or (signal.IsInIO(), signal.IsOutIO()) != (
            port.direction == "input", port.direction == "output"
        ):
            raise ValueError(f"{port.name}: wrong direction, expected {port.direction}")

    def input_signals(self):
        """Provide the validated leaves to the Toffee SignalDriver claim."""
        return tuple(self._signals[name] for name in INPUT_PORTS)

    @contextmanager
    def claim_inputs(self, owner):
        """Yield a full-window writer, revoked when its owner exits."""
        if self._claim is not None:
            raise RuntimeError(f"SinkA input claim conflict: {owner} vs {self._claim[0]}")
        claim = (owner, object())
        self._claim = claim

        def write(values):
            if self._claim is not claim:
                raise RuntimeError(f"SinkA input claim is inactive: {owner}")
            missing = INPUT_PORTS.keys() - values.keys()
            extra = values.keys() - INPUT_PORTS.keys()
            if missing or extra:
                raise ValueError(f"SinkA input window: missing {sorted(missing)}, extra {sorted(extra)}")
            for name, port in INPUT_PORTS.items():
                value = values[name]
                if type(value) is not int or not 0 <= value < (1 << port.width):
                    raise ValueError(f"{name}: {value!r} does not fit {port.width} bits")
            for name in INPUT_PORTS:
                self._signals[name].value = values[name]

        try:
            for name in INPUT_PORTS:
                self._signals[name].AsImmWrite()
            yield write
        finally:
            self._claim = None

    def read_channel(self, channel):
        """Read a channel's pins as values without exposing write access."""
        return {field: int(self._signals[port.name].value)
                for field, port in CHANNELS[channel].items()}
