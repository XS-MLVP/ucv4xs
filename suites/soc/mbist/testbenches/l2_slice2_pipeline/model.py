"""Independent clock properties for the registered native observation windows."""

from .transactions import Phase


def window_clock_position(phase: Phase, half_tick: int) -> tuple[int, int]:
    """Return the expected rising-edge index and clock level for a planned phase.

    On the initialized XClock, positive even half-ticks are stable rising
    edges and odd half-ticks are stable low phases. PRE names the upcoming
    edge, POST names the current edge, and other windows name the last edge.
    The half-tick is a simulator coordinate. No MBIST pin enters this property.
    """
    if half_tick < 1:
        raise AssertionError("A planned observation needs an initialized native clock")

    completed_edges, low_phase = divmod(half_tick, 2)
    if phase == "POST":
        if low_phase:
            raise AssertionError(f"POST requires a native rising half-tick, got {half_tick}")
        return completed_edges, 1

    if not low_phase:
        raise AssertionError(f"{phase} requires a native low half-tick, got {half_tick}")
    if phase == "PRE":
        return completed_edges + 1, 0
    return completed_edges, 0
