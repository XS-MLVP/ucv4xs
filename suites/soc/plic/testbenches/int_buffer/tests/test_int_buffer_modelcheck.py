"""Pure model self-checks for inferred stable-event candidate rules."""

import pytest

from suites.soc.plic.testbenches.int_buffer.model import IntBufferReferenceModel
from suites.soc.plic.testbenches.int_buffer.transactions import Event, EventKind


pytestmark = [pytest.mark.selftest, pytest.mark.modelcheck]


def _model():
    return IntBufferReferenceModel(
        clock=0,
        reset=0,
        data=0,
        output=0,
        reset_was_explicitly_asserted=True,
    )


def _event(kind, before, after, data=None):
    return Event(kind, before, after, data)


def test_sampling_is_visible_after_rising_edge_not_data_change():
    model = _model()

    data_change = model.advance(_event(EventKind.DATA, 0, 0, 1))
    assert (data_change.before_output, data_change.after_output) == (0, 0)
    assert "stable" in data_change.precondition

    assert data_change.after_output != 1  # A combinational-through-data rule predicts 1 early.

    edge = model.advance(_event(EventKind.RISE, 0, 1))
    assert (edge.before_output, edge.after_output) == (0, 1)
    assert "settled" in edge.visibility


def test_data_changes_and_falling_edge_hold_last_rising_sample():
    model = _model()
    model.advance(_event(EventKind.DATA, 0, 0, 1))
    model.advance(_event(EventKind.RISE, 0, 1))

    changed = model.advance(_event(EventKind.DATA, 1, 1, 0))
    assert changed.after_output == 1
    falling = model.advance(_event(EventKind.FALL, 1, 1))
    assert falling.after_output == 1
    assert falling.after_output != 0  # Data-transparent and falling-edge samplers predict 0.


def test_separate_reset_assertion_clears_without_clock_edge():
    model = _model()
    model.advance(_event(EventKind.DATA, 0, 0, 1))
    model.advance(_event(EventKind.RISE, 0, 1))

    reset = model.advance(_event(EventKind.ASSERT_RESET, 1, 0))
    assert (reset.before_output, reset.after_output) == (1, 0)
    assert "clock is stable" in reset.precondition
    assert reset.after_output != reset.before_output  # Synchronous-only reset predicts 1.


def test_stable_asserted_reset_has_priority_over_high_input_on_rising_edge():
    model = _model()
    model.advance(_event(EventKind.ASSERT_RESET, 0, 0))
    model.advance(_event(EventKind.DATA, 0, 0, 1))

    edge = model.advance(_event(EventKind.RISE, 0, 0))
    assert edge.after_output == 0
    assert edge.after_output != 1  # Sampling data despite reset predicts 1.


def test_reset_release_does_not_sample_or_restore_output():
    model = _model()
    model.advance(_event(EventKind.ASSERT_RESET, 0, 0))
    model.advance(_event(EventKind.DATA, 0, 0, 1))

    release = model.advance(_event(EventKind.RELEASE_RESET, 0, 0))
    assert (release.before_output, release.after_output) == (0, 0)
    assert release.after_output != 1  # Sample-on-release predicts 1.


def test_first_rising_edge_after_separate_release_samples_current_input():
    model = _model()
    model.advance(_event(EventKind.ASSERT_RESET, 0, 0))
    model.advance(_event(EventKind.RELEASE_RESET, 0, 0))
    model.advance(_event(EventKind.DATA, 0, 0, 1))

    first_edge = model.advance(_event(EventKind.RISE, 0, 1))
    assert (first_edge.before_output, first_edge.after_output) == (0, 1)
    assert first_edge.after_output != 0  # A one-edge recovery delay predicts 0.


def test_model_requires_explicit_reset_and_separate_clock_phases():
    with pytest.raises(ValueError, match="explicitly planned reset"):
        IntBufferReferenceModel(
            clock=0,
            reset=0,
            data=0,
            output=0,
            reset_was_explicitly_asserted=False,
        )

    model = IntBufferReferenceModel(
        clock=1,
        reset=0,
        data=0,
        output=0,
        reset_was_explicitly_asserted=True,
    )
    with pytest.raises(ValueError, match="rising event requires low phase"):
        model.advance(_event(EventKind.RISE, 0, 1))
