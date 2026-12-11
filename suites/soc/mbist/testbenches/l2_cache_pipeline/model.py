"""Local return oracle for the public-292ba8ef6 DefaultConfig port cut."""

from dataclasses import replace

from .transactions import Expectation, Feedback, feedback_levels


def sampled_return(*, previous_lane: int, feedback: tuple[Feedback, ...]) -> int:
    """Predict the 256-bit t+ value for an already scheduled local return write.

    See L2MB-RETURN in docs/spec/design/l2_cache_pipeline.md. The caller
    supplies the t- lane from known stimulus history and the five t- peer
    input levels. For a narrow peer the validated unsigned value represents
    the zero-extended result. This port-level relation has inferred basis.
    """
    if type(previous_lane) is not int or not 0 <= previous_lane < 5:
        raise ValueError('sampled return requires a known previous lane in 0..4')
    levels = tuple(feedback_levels(feedback))
    return levels[previous_lane]['outdata']


def with_sampled_return(
    expect: Expectation, *, previous_lane: int, feedback: tuple[Feedback, ...],
) -> Expectation:
    """Build the rising-phase expectation consumed by the existing PhaseChecker."""
    data = sampled_return(previous_lane=previous_lane, feedback=feedback)
    return replace(expect, outputs=replace(expect.outputs, data=data))
