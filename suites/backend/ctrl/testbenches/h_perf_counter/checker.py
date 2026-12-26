from .model import increment
from .transactions import Events


def check_result(events: Events, observed: int):
    expected = increment(events)
    assert observed == expected, f"fourth edge: {events} expected {expected}, got {observed}"
