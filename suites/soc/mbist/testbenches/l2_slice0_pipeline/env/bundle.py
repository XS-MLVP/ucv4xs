"""Physical bindings for the 35 exported L2Slice MBIST leaf pins.

The binding is deliberately explicit: a missing field, extra field, direction
mismatch, or width mismatch raises instead of being padded with zeros.  The
native view is the generated wrapper for the current public-9b0eeb0a5 RTL.
"""

from dataclasses import dataclass
from types import MappingProxyType
from weakref import WeakKeyDictionary

from toffee import Bundle


class BindingError(ValueError):
    """The native package does not implement the registered leaf interface."""


class ClaimError(ValueError):
    """A physical input was claimed twice or assigned to the wrong owner."""


@dataclass(frozen=True)
class Port:
    direction: str
    width: int


# Cross-checked with inputs/rtl/L2Slice.sv and the generated wrapper:
# 15 inputs (including clock) and 20 outputs.  Child widths are projections of
# the parent payload and must not be widened to hide a mismatch.
PORTS = MappingProxyType({
    "clock": Port("input", 1),
    "reset": Port("input", 1),
    "mbist_array": Port("input", 6),
    "mbist_all": Port("input", 1),
    "mbist_req": Port("input", 1),
    "mbist_ack": Port("output", 1),
    "mbist_writeen": Port("input", 1),
    "mbist_be": Port("input", 8),
    "mbist_addr": Port("input", 13),
    "mbist_indata": Port("input", 148),
    "mbist_readen": Port("input", 1),
    "mbist_addr_rd": Port("input", 13),
    "mbist_outdata": Port("output", 148),
    "toNextPipeline_0_array": Port("output", 5),
    "toNextPipeline_0_all": Port("output", 1),
    "toNextPipeline_0_req": Port("output", 1),
    "toNextPipeline_0_ack": Port("input", 1),
    "toNextPipeline_0_writeen": Port("output", 1),
    "toNextPipeline_0_be": Port("output", 8),
    "toNextPipeline_0_addr": Port("output", 10),
    "toNextPipeline_0_indata": Port("output", 148),
    "toNextPipeline_0_readen": Port("output", 1),
    "toNextPipeline_0_addr_rd": Port("output", 10),
    "toNextPipeline_0_outdata": Port("input", 148),
    "toNextPipeline_1_array": Port("output", 6),
    "toNextPipeline_1_all": Port("output", 1),
    "toNextPipeline_1_req": Port("output", 1),
    "toNextPipeline_1_ack": Port("input", 1),
    "toNextPipeline_1_writeen": Port("output", 1),
    "toNextPipeline_1_be": Port("output", 1),
    "toNextPipeline_1_addr": Port("output", 13),
    "toNextPipeline_1_indata": Port("output", 137),
    "toNextPipeline_1_readen": Port("output", 1),
    "toNextPipeline_1_addr_rd": Port("output", 13),
    "toNextPipeline_1_outdata": Port("input", 137),
})
DRIVE_PINS = frozenset(
    name for name, port in PORTS.items()
    if port.direction == "input" and name != "clock"
)
OBSERVE_PINS = frozenset(
    name for name, port in PORTS.items() if port.direction == "output"
)


class L2SliceBundle:
    """Bind the native XPort and coordinate ownership across all its views."""

    _claims_by_dut = WeakKeyDictionary()

    def __init__(self, dut):
        self._dut = dut
        self._pins = Bundle(self._bind(dut.GetXPort()), path="l2_slice0_pipeline")
        self._sample = self._pins.compile_sampler()
        self._claimed = set()

    @staticmethod
    def _bind(xport):
        exported = set(xport.GetKeys())
        missing = PORTS.keys() - exported
        extra = exported - PORTS.keys()
        if missing or extra:
            raise BindingError(
                f"L2Slice exports: missing={sorted(missing)}, extra={sorted(extra)}"
            )

        pins = {}
        for name, port in PORTS.items():
            pin = xport.Get(name)
            if pin is None:
                raise BindingError(f"{name}: no native binding")
            # XData represents a scalar with constructor width 0.
            width = pin.W() or 1
            direction = (
                bool(pin.IsInIO()), bool(pin.IsOutIO()), bool(pin.IsBiIO())
            )
            expected_direction = (
                port.direction == "input",
                port.direction == "output",
                False,
            )
            if width != port.width or direction != expected_direction:
                raise BindingError(
                    f"{name}: expected {port.direction}[{port.width}], "
                    f"got width={width}, "
                    f"(input, output, inout)={direction}"
                )
            pins[name] = pin
        return pins

    def claim(self, owner: str, names):
        """Atomically reserve real inputs; only the clock backend owns clock."""
        names = tuple(names)
        if not names or len(set(names)) != len(names):
            raise ClaimError(f"{owner}: empty or duplicate input claim {names}")
        allowed = {"clock"} if owner == "clock-backend" else DRIVE_PINS
        invalid = set(names) - allowed
        if invalid:
            raise ClaimError(
                f"{owner}: inputs outside ownership {sorted(invalid)}"
            )
        claims = self._claims_by_dut.setdefault(self._dut, {})
        conflicts = {name: claims[name] for name in names if name in claims}
        if conflicts:
            raise ClaimError(f"{owner}: inputs already claimed {conflicts}")
        claims.update(dict.fromkeys(names, owner))
        self._claimed.update(names)
        return MappingProxyType({name: self._pins[name] for name in names})

    def snapshot(self):
        """Read all 35 pins before the scheduler can advance any phase."""
        return self._sample()

    def release(self):
        claims = self._claims_by_dut.get(self._dut, {})
        for name in self._claimed:
            del claims[name]
        self._claimed.clear()


__all__ = [
    "BindingError",
    "ClaimError",
    "DRIVE_PINS",
    "L2SliceBundle",
    "OBSERVE_PINS",
    "PORTS",
    "Port",
]
