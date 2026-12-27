"""Exact port binding for the fixed L2Cache observation cut."""

from dataclasses import dataclass
from types import MappingProxyType

from toffee import Bundle, SignalDriver


@dataclass(frozen=True)
class PortField:
    port: str
    width: int
    direction: str
    owner: str


def _fields(prefix, widths, inputs, owner):
    return MappingProxyType({
        field: PortField(
            prefix + field,
            width,
            "in" if field in inputs else "out",
            owner if field in inputs else "dut",
        )
        for field, width in widths.items()
    })


_COMMAND = {
    "array": 7,
    "all": 1,
    "req": 1,
    "writeen": 1,
    "be": 64,
    "addr": 13,
    "indata": 256,
    "readen": 1,
    "addr_rd": 13,
}
_FEEDBACK = {"ack": 1, "outdata": 256}
# Design spec, fixed interface / distribution slices. Order is physical lane order.
_LANES = (
    (5, 9, 64, 256),
    (6, 13, 8, 148),
    (6, 13, 8, 148),
    (7, 13, 8, 148),
    (7, 13, 8, 148),
)

PORT_FIELDS = MappingProxyType({
    "timing": MappingProxyType({
        "clock": PortField("clock", 1, "in", "clock-backend"),
        "reset": PortField("reset", 1, "in", "reset-driver"),
    }),
    "upstream": _fields(
        "mbist_", _COMMAND | _FEEDBACK, _COMMAND, "command-driver"
    ),
    **{
        f"lane{i}": _fields(
            f"toNextPipeline_{i}_",
            _COMMAND | {
                "array": array,
                "addr": addr,
                "addr_rd": addr,
                "be": be,
                "indata": data,
                "ack": 1,
                "outdata": data,
            },
            _FEEDBACK,
            f"feedback-driver[{i}]",
        )
        for i, (array, addr, be, data) in enumerate(_LANES)
    },
})


class PortBindingError(ValueError):
    """Native interface differs from the reviewed fixed port contract."""


def bind_ports(dut):
    """Validate the native fields and bind exactly those leaves to Toffee."""
    export = dut.GetXPort()
    seen = {}
    groups = {}
    for group, fields in PORT_FIELDS.items():
        pins = {}
        for field, spec in fields.items():
            if not export.Has(spec.port):
                raise PortBindingError(
                    f"missing DUT port {spec.port} ({group}.{field})"
                )
            pin = export.Get(spec.port)
            if pin is None:
                raise PortBindingError(f"unbound DUT port {spec.port}")
            width = pin.W() or 1  # XData represents one logic bit with W() == 0.
            if width != spec.width:
                raise PortBindingError(
                    f"{spec.port}: width {width}, expected {spec.width}"
                )
            direction = pin.In if spec.direction == "in" else pin.Out
            if pin.mIOType != direction:
                raise PortBindingError(
                    f"{spec.port}: direction {pin.mIOType}, expected {spec.direction}"
                )
            key = pin.CSelf()
            if key in seen:
                raise PortBindingError(
                    f"{spec.port}: duplicates native leaf {seen[key]}"
                )
            seen[key] = spec.port
            canonical = getattr(dut, spec.port, None)
            if canonical is None or canonical.CSelf() != key:
                raise PortBindingError(
                    f"{spec.port}: XPort and generated leaf disagree"
                )
            pins[field] = canonical
        groups[group] = Bundle(pins, path=f"l2_cache_pipeline.{group}")
    expected = {
        field.port
        for fields in PORT_FIELDS.values()
        for field in fields.values()
    }
    extras = set(export.GetKeys()) - expected
    if extras:
        raise PortBindingError(f"unreviewed exported ports: {sorted(extras)}")
    if not dut.GetXClock().HasClockPin(dut.clock):
        raise PortBindingError(
            "clock: native fixture did not register the clock pin"
        )
    return Bundle(groups, path="l2_cache_pipeline")


class DriveGroup(SignalDriver):
    """Claim the exact inputs for one role and drive a complete level update."""

    def __init__(self, ports, group, *, owner):
        self._fields = {
            name: spec
            for name, spec in PORT_FIELDS[group].items()
            if spec.owner == owner and spec.direction == "in"
        }
        if not self._fields or owner == "clock-backend":
            raise PortBindingError(f"{group}: no writable fields for {owner}")
        self._pins = {name: ports[group][name] for name in self._fields}
        self._owner = owner
        self._closed = False
        super().__init__(self._pins.values(), name=owner)

    def close(self):
        super().close()
        self._closed = True

    async def send(self, levels):
        if self._closed:
            raise RuntimeError(f"{self._owner}: closed driver")
        missing = self._fields.keys() - levels.keys()
        extra = levels.keys() - self._fields.keys()
        if missing or extra:
            raise ValueError(
                f"{self._owner}: missing {sorted(missing)}, "
                f"unexpected {sorted(extra)}"
            )
        for name, spec in self._fields.items():
            value = levels[name]
            if type(value) is not int or not 0 <= value < (1 << spec.width):
                raise ValueError(
                    f"{spec.port}: {value!r} is outside unsigned {spec.width} bits"
                )
        for name, pin in self._pins.items():
            pin.ImmSet(levels[name])
