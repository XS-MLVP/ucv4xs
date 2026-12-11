"""Bind the four exported pins and partition driver ownership."""

from dataclasses import dataclass
from importlib import import_module

from toffee import Bundle

import xspcomm as xsp


@dataclass(frozen=True)
class PinSpec:
    direction: int
    width: int


PORTS = {
    "clock": PinSpec(xsp.XData.In, 1),
    "reset": PinSpec(xsp.XData.In, 1),
    "auto_in_0": PinSpec(xsp.XData.In, 1),
    "auto_out_0": PinSpec(xsp.XData.Out, 1),
}


class IntBufferBundle(Bundle):
    """Explicit native binding for a leaf with no ready/valid channel.

    Picker represents scalar XData with mWidth=0. A separate owner is
    required for the backend clock and for the level-input driver.
    """

    def __init__(self, dut):
        if getattr(dut, "_int_buffer_bundle", None) is not None:
            raise ValueError("DUT already has an IntBufferBundle")
        xdata = import_module(type(dut).__module__).xsp.XData
        pins = {}
        pointers = set()
        for name, spec in PORTS.items():
            pin = getattr(dut, name, None)
            if not isinstance(pin, xdata):
                raise ValueError(f"missing native XData field: {name}")
            width = max(1, pin.mWidth)
            if width != spec.width or pin.mIOType != spec.direction:
                raise ValueError(
                    f"{name}: expected direction={spec.direction}, width={spec.width}; "
                    f"got direction={pin.mIOType}, width={width}"
                )
            pointer = int(pin.this)
            if pointer in pointers:
                raise ValueError(f"duplicate native pin binding: {name}")
            pointers.add(pointer)
            pins[name] = pin
        super().__init__(pins, path="int_buffer")
        self._pins = pins
        self._claims = {}
        dut._int_buffer_bundle = self

    def claim(self, owner, *names):
        """Atomically reserve input pins for exactly one driving component."""
        if owner is None or not names or len(set(names)) != len(names):
            raise ValueError("claim requires an owner and distinct input names")
        for name in names:
            if name not in PORTS or PORTS[name].direction != xsp.XData.In:
                raise ValueError(f"not a writable input: {name}")
            if name in self._claims:
                raise ValueError(f"driver claim conflict: {name}")
        for name in names:
            self._claims[name] = owner

    def write(self, owner, name, value):
        """Immediate level writes are restricted to the claimed owner."""
        if name not in self._claims or self._claims[name] is not owner:
            raise ValueError(f"unowned input write: {name}")
        if name == "clock":
            raise ValueError("clock is advanced only by the Execution backend")
        if type(value) is not int or value not in (0, 1):
            raise ValueError(f"{name} requires a binary integer")
        self._pins[name].ImmSet(value)

    def read(self):
        """Copy all four current pin values in the same scheduler phase."""
        return tuple(int(self._pins[name].U()) for name in PORTS)
