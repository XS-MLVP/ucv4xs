from toffee import Bundle
from toffee.data import drive_data
from toffee.signals import sample_signal, signal_width

from .checker import check_intervals
from .coverage import case, checked_segments
from .transactions import Interval, Segment


class Environment:
    def __init__(self, dut):
        self._dut = dut
        self._inputs = Bundle(nf=dut.in_nf, size=dut.in_eewOH)
        self._pairs = [
            (getattr(dut, f"out_idxRangeVec_{slot}_from"), getattr(dut, f"out_idxRangeVec_{slot}_until"))
            for slot in range(8)
        ]
        if (signal_width(dut.in_nf), signal_width(dut.in_eewOH)) != (3, 4):
            raise ValueError("expected NF[2:0] and one-hot EEW[3:0]")
        if any(signal_width(pin) != 8 for pair in self._pairs for pin in pair):
            raise ValueError("range bounds must represent 128")
        for pin in self._inputs.values():
            pin.AsImmWrite()
        self._coverage = checked_segments()

    def map_segment(self, segment: Segment) -> tuple[Interval, ...]:
        drive_data(self._inputs, dict(nf=segment.fields - 1, size=segment.element_bytes))
        self._dut.RefreshComb()
        actual = tuple(Interval(sample_signal(start).as_int(), sample_signal(stop).as_int())
                       for start, stop in self._pairs)
        check_intervals(segment, actual)
        self._coverage.sample({"segment": case(segment)})
        return actual

    def require_all_segments(self):
        self._coverage.assert_coverage(100)
