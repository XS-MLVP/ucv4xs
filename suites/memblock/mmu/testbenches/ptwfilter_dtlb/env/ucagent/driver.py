"""Single owner/driver for every PTWFilter_1 input pin.

The driver owns the input Bundle and refuses a second live owner for the same
DUT instance. Clock is owned by the Execution backend and is intentionally not
part of the driven bundle. All fields are written on every cycle so an omitted
transaction cannot silently retain stale pin values.
"""

from typing import Dict

from suites.memblock.mmu.testbenches.ptwfilter_dtlb.env.ucagent.transactions import CycleInputs


class PTWFilterDriver:
    """Drive the complete input bundle for one cycle at a time."""

    _owners: Dict[int, "PTWFilterDriver"] = {}

    def __init__(self, dut, inputs, clock, *, name: str = "ptwfilter-input") -> None:
        key = id(dut)
        existing = self._owners.get(key)
        if existing is not None and not existing.closed:
            raise RuntimeError(
                f"input pins of DUT {dut!r} already owned by {existing.name}; "
                "only one driver may drive the same pins"
            )
        self._dut = dut
        self.name = name
        self._inputs = inputs
        self.clock = clock
        self._closed = False
        for item in inputs.leaves():
            if isinstance(item, tuple):
                pin = next(
                    (part for part in item if hasattr(part, "AsImmWrite")), None
                )
                if pin is None:
                    raise TypeError(f"unexpected Bundle leaf entry: {item!r}")
            else:
                pin = item
            pin.AsImmWrite()
        self._owners[key] = self

    @property
    def closed(self) -> bool:
        return self._closed

    def _require_open(self) -> None:
        if self._closed:
            raise RuntimeError(f"{self.name} is closed")

    def drive(self, values: dict) -> None:
        """Write a complete input bundle shape; extra/missing fields raise."""
        self._require_open()
        if not isinstance(values, dict):
            raise TypeError("input values must be a mapping")
        self._inputs.drive(values)

    def drive_cycle(self, cycle_inputs: CycleInputs) -> None:
        if not isinstance(cycle_inputs, CycleInputs):
            raise TypeError("cycle_inputs must be a CycleInputs instance")
        self.drive(cycle_inputs.to_bundle_values())

    def close(self) -> None:
        if self._closed:
            return
        try:
            self._inputs.drive(CycleInputs().to_bundle_values())
        finally:
            self._closed = True
            if self._owners.get(id(self._dut)) is self:
                del self._owners[id(self._dut)]
