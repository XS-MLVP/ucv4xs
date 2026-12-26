from .transactions import ResetLevels, ResetObservation


def check_reset(levels: ResetLevels, expected: ResetObservation, actual: ResetObservation):
    for phase in ("before_edge", "after_edge"):
        wanted = getattr(expected, phase)
        observed = getattr(actual, phase)
        assert observed == wanted, f"{phase}: {levels}, expected {wanted}, got {observed}"
