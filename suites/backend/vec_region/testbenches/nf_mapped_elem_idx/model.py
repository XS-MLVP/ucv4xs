from .transactions import Interval, Segment


def intervals(segment: Segment) -> tuple[Interval, ...]:
    capacity = 16 // segment.element_bytes
    result = []
    start = 0
    while len(result) < 8:
        result.extend([Interval(start, start + capacity)] * segment.fields)
        start += capacity
    return tuple(result[:8])
