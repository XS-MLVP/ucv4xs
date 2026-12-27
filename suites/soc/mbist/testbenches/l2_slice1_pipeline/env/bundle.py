"""Validated Picker port binding and exclusive input ownership for L2Slice_1."""

from dataclasses import dataclass
from types import MappingProxyType

from toffee import Bundle, Field, LogicValue


class BindingError(ValueError):
    """The native export disagrees with the accepted physical port map."""


class ClaimError(RuntimeError):
    """A component attempted to claim a pin outside its ownership."""


@dataclass(frozen=True)
class Port:
    direction: str
    width: int
    writer: str


_COMMAND = {
    "array": 6, "all": 1, "req": 1, "writeen": 1, "be": 8,
    "addr": 13, "indata": 148, "readen": 1, "addr_rd": 13,
}
PORTS = MappingProxyType({
    "clock": Port("input", 1, "execution"),
    "reset": Port("input", 1, "drive"),
    **{f"mbist_{name}": Port("input", width, "drive")
       for name, width in _COMMAND.items()},
    "mbist_ack": Port("output", 1, "rtl"),
    "mbist_outdata": Port("output", 148, "rtl"),
    **{f"toNextPipeline_{lane}_{name}": Port("output", width, "rtl")
       for lane, overrides in enumerate((
           {"addr": 10, "addr_rd": 10},
           {"be": 1, "indata": 137},
       ))
       for name, width in (_COMMAND | overrides).items()},
    **{f"toNextPipeline_{lane}_{name}": Port("input", width, "drive")
       for lane, data_width in enumerate((148, 137))
       for name, width in (("ack", 1), ("outdata", data_width))},
})
DRIVEN_PORTS = tuple(name for name, port in PORTS.items() if port.writer == "drive")
OUTPUT_PORTS = frozenset(name for name, port in PORTS.items() if port.direction == "output")


class PipelineBundle:
    """Bind the accepted fields to their matching native XPort entries.

    The Monitor receives a value-only reader. Drive claims reset and command/
    feedback inputs. Execution claims clock and advances it through XClock.
    """

    def __init__(self, dut):
        xport = dut.GetXPort()
        pins = {}
        addresses = set()
        for name, spec in PORTS.items():
            pin = getattr(dut, name, None)
            if pin is None or not xport.Has(name):
                raise BindingError(f"{name}: missing native pin binding")
            registered = xport.Get(name)
            address = int(pin.this)
            if registered is None or address in addresses:
                raise BindingError(f"{name}: inconsistent native pin binding")
            # Picker's scalar XData stores mWidth=0.
            width = max(1, pin.mWidth)
            if width != spec.width:
                raise BindingError(f"{name}: expected width {spec.width}, got {width}")
            direction_matches = pin.IsInIO() if spec.direction == "input" else pin.IsOutIO()
            if not direction_matches or (spec.direction == "input" and pin.IsReadonly()):
                raise BindingError(f"{name}: expected writable input" if spec.direction == "input"
                                   else f"{name}: expected output")
            # XPort.Get returns an XData copy. Compare its export metadata
            # and retain the actual generated attribute for live access.
            if (registered.mWidth, registered.mIOType, registered.GetBackendKind()) != (
                pin.mWidth, pin.mIOType, pin.GetBackendKind()
            ):
                raise BindingError(f"{name}: inconsistent native pin binding")
            pins[name] = pin
            addresses.add(address)
        unexpected = set(xport.GetKeys()) - PORTS.keys()
        if unexpected:
            raise BindingError(f"unexpected native pin bindings: {sorted(unexpected)}")
        self._signals = Bundle.bind(
            dut, {name: Field(name, spec.width) for name, spec in PORTS.items()},
            path="l2_slice1_pipeline",
        )
        self._pins = pins
        self._owners = {}

    def claim(self, role, *names):
        """Claim a set atomically. The lease is unique even for the same role."""
        if not names or len(set(names)) != len(names):
            raise ClaimError(f"{role}: expected a non-empty set of distinct pins")
        for name in names:
            spec = PORTS.get(name)
            if spec is None:
                raise ClaimError(f"{name}: unknown physical pin")
            if name in self._owners:
                raise ClaimError(f"{name}: already claimed by {self._owners[name].role}")
            if spec.direction != "input" or spec.writer != role:
                raise ClaimError(f"{name}: write owner is {spec.writer}, got {role}")
        lease = _Lease(self, role, names)
        self._owners.update(dict.fromkeys(names, lease))
        return lease

    def read_all(self):
        return {
            name: value.value if isinstance(value, LogicValue) and not value.x_mask else value
            for name, value in dict(self._signals.sample()).items()
        }


class _Lease:
    def __init__(self, bundle, role, names):
        self._bundle = bundle
        self.role = role
        self.names = names

    def pin(self, name):
        if self._bundle._owners.get(name) is not self:
            raise ClaimError(f"{name}: no active {self.role} claim")
        return self._bundle._pins[name]

    def signals(self):
        return tuple(self._bundle._signals[name] for name in self.names)

    def close(self):
        for name in self.names:
            if self._bundle._owners.get(name) is self:
                del self._bundle._owners[name]


def check_native_ports(dut):
    """Exercise live Bundle sampling and return the size of the bound export."""
    return len(PipelineBundle(dut).read_all())


def probe_bundle(dut, fault):
    """Inject one binding or ownership fault through the normal constructor."""
    if fault == "duplicate clock":
        bundle = PipelineBundle(dut)
        owner = bundle.claim("execution", "clock")
        try:
            bundle.claim("execution", "clock")
        finally:
            owner.close()
        return

    port, attribute, replacement = {
        "missing reset": ("reset", None, None),
        "wrong width": ("mbist_addr", "mWidth", 12),
        "wrong direction": ("mbist_ack", "IsOutIO", lambda: False),
        "alias": ("toNextPipeline_0_all", None, dut.mbist_all),
    }[fault]

    class ExportView:
        def __getattr__(self, name):
            pin = getattr(dut, name)
            if name != port:
                return pin
            if attribute is None:
                return replacement

            class PinView:
                def __getattr__(self, key):
                    return replacement if key == attribute else getattr(pin, key)

            return PinView()

    PipelineBundle(ExportView())
