from .model import intervals
from .transactions import Interval, Segment


def check_intervals(segment: Segment, actual: tuple[Interval, ...]):
    assert len(actual) == 8, f"{segment}: expected 8 slots, got {len(actual)}"
    for slot, (wanted, got) in enumerate(zip(intervals(segment), actual, strict=True)):
        assert wanted == got, f"{segment}, slot {slot}: expected {wanted}, got {got}"
