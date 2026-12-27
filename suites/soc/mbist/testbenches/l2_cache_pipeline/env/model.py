"""Adapters from the independent model to checker expectations."""

from dataclasses import replace

from suites.soc.mbist.testbenches.l2_cache_pipeline.model import L2CacheModel, sampled_return

from .transactions import Expectation, Feedback


def with_sampled_return(
    expect: Expectation,
    *,
    previous_lane: int,
    feedback: tuple[Feedback, ...],
) -> Expectation:
    """Attach the independently computed return data to a phase expectation."""
    data = sampled_return(previous_lane=previous_lane, feedback=feedback)
    return replace(expect, outputs=replace(expect.outputs, data=data))


def expectation_from_model(
    model: L2CacheModel,
    *,
    feedback: tuple[Feedback, ...],
    source: str,
    checked: frozenset[str] = frozenset(),
) -> Expectation:
    """Convert one immutable model state and scripted feedback into an expectation."""
    return Expectation(
        outputs=model.observe(feedback),
        source=source,
        checked=checked,
    )
