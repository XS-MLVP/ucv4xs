from toffee import Bundle
from toffee.data import drive_data
from toffee.signals import sample_signal, signal_width

from .checker import check_offset
from .coverage import case, checked_elements
from .transactions import Element


class Environment:
    def __init__(self, dut):
        self._dut = dut
        self._inputs = Bundle(size=dut.in_eewOH, index=dut.in_idx)
        self._offset = dut.out_offset
        if tuple(map(signal_width, (*self._inputs.values(), self._offset))) != (4, 7, 4):
            raise ValueError("expected the VLEN=128 offset interface")
        for pin in self._inputs.values():
            pin.AsImmWrite()
        self._coverage = checked_elements()

    def locate(self, element: Element) -> int:
        drive_data(self._inputs, dict(size=element.size_bytes, index=element.index))
        self._dut.RefreshComb()
        actual = sample_signal(self._offset).as_int()
        check_offset(element, actual)
        self._coverage.sample({"element": case(element)})
        return actual

    def require_all_elements(self):
        self._coverage.assert_coverage(100)
