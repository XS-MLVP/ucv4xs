"""Pure candidate-model and checker self-checks.

Oracle basis and scope:

* Source: ``ut_project/docs/spec/design/int_buffer.md`` records six inferred
  stable-event rules for the public-9b0eeb0a5 IntBuffer leaf. No independent
  producer, reset-timing, startup, or integration contract is available, so
  these checks validate the candidate model and checker mechanics only.
* Identity and granularity: one monotonically numbered event owns an ordered
  ``before``/``after`` pair. Every snapshot contains all four one-bit pins.
* State: the model starts only after a planned explicit reset. It accepts
  separated binary DATA, reset, rising-edge, falling-edge, and quiet events.
* Non-claims: the checks do not establish production stimulus legality, exact
  coincident-event ordering, power-up state, physical timing, or hardware
  conformance. They do not use live DUT output as expected data.

The local ``wrong_*`` expressions in the assertions are representative faulty
rules: combinational data pass-through, falling-edge sampling, synchronous-only
reset, reset ignoring priority, sample-on-release, and one-edge recovery delay.
"""

from dataclasses import replace
from types import SimpleNamespace

import pytest

from suites.soc.plic.testbenches.int_buffer.checker import EventChecker
from suites.soc.plic.testbenches.int_buffer.model import IntBufferReferenceModel
from suites.soc.plic.testbenches.int_buffer.transactions import Event, EventKind, Observation, Pins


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


def _observation(uid, position, event, pins):
    return Observation(uid, position, event, pins)


def test_data_changes_and_falling_edge_hold_previous_sample():
    model = _model()

    data_high = model.advance(_event(EventKind.DATA, 0, 0, 1))
    assert (data_high.before_output, data_high.after_output) == (0, 0)
    assert data_high.after_output != 1  # Combinational pass-through predicts 1.

    rising = model.advance(_event(EventKind.RISE, 0, 1))
    assert (rising.before_output, rising.after_output) == (0, 1)

    data_low = model.advance(_event(EventKind.DATA, 1, 1, 0))
    assert (data_low.before_output, data_low.after_output) == (1, 1)
    assert data_low.after_output != 0  # Data-transparent output predicts 0.

    falling = model.advance(_event(EventKind.FALL, 1, 1))
    assert (falling.before_output, falling.after_output) == (1, 1)
    assert falling.after_output != 0  # Falling-edge sampling predicts 0.

    same_value = model.advance(_event(EventKind.DATA, 1, 1, 1))
    quiet = model.advance(_event(EventKind.QUIET, 1, 1))
    assert (same_value.after_output, quiet.after_output) == (1, 1)


def test_separate_reset_assertion_clears_without_clock_edge():
    model = _model()
    model.advance(_event(EventKind.DATA, 0, 0, 1))
    model.advance(_event(EventKind.RISE, 0, 1))

    asserted = model.advance(_event(EventKind.ASSERT_RESET, 1, 0))
    assert (asserted.before_output, asserted.after_output) == (1, 0)
    assert "clock is stable" in asserted.precondition
    assert asserted.after_output != 1  # Synchronous-only reset predicts 1.


def test_asserted_reset_has_priority_over_high_input_on_rising_edge():
    model = _model()
    model.advance(_event(EventKind.ASSERT_RESET, 0, 0))
    model.advance(_event(EventKind.DATA, 0, 0, 1))

    rising = model.advance(_event(EventKind.RISE, 0, 0))
    assert (rising.before_output, rising.after_output) == (0, 0)
    assert rising.after_output != 1  # Sampling while reset is high predicts 1.


def test_reset_release_holds_zero_and_first_edge_samples_immediately():
    model = _model()
    model.advance(_event(EventKind.ASSERT_RESET, 0, 0))
    model.advance(_event(EventKind.DATA, 0, 0, 1))

    released = model.advance(_event(EventKind.RELEASE_RESET, 0, 0))
    assert (released.before_output, released.after_output) == (0, 0)
    assert released.after_output != 1  # Sample-on-release predicts 1.

    first_edge = model.advance(_event(EventKind.RISE, 0, 1))
    assert (first_edge.before_output, first_edge.after_output) == (0, 1)
    assert first_edge.after_output != 0  # One-edge recovery delay predicts 0.


def test_model_predictions_do_not_read_declared_expectations():
    canonical = _model()
    misleading = _model()
    canonical.advance(_event(EventKind.DATA, 0, 0, 1))
    misleading.advance(_event(EventKind.DATA, 0, 0, 1))
    declared_wrong = _event(EventKind.RISE, 1, 0)
    declared_right = _event(EventKind.RISE, 0, 1)

    from_wrong = canonical.advance(declared_wrong)
    from_right = misleading.advance(declared_right)

    assert (from_wrong.before_output, from_wrong.after_output) == (0, 1)
    assert from_wrong == from_right


def test_model_requires_explicit_reset_and_binary_post_reset_state():
    with pytest.raises(ValueError, match="explicitly planned reset"):
        IntBufferReferenceModel(
            clock=0,
            reset=0,
            data=0,
            output=0,
            reset_was_explicitly_asserted=False,
        )
    with pytest.raises(ValueError, match="post-reset starting state"):
        IntBufferReferenceModel(
            clock=0,
            reset=0,
            data=0,
            output=1,
            reset_was_explicitly_asserted=True,
        )
    with pytest.raises(ValueError, match="clock must be a binary integer"):
        IntBufferReferenceModel(
            clock=2,
            reset=0,
            data=0,
            output=0,
            reset_was_explicitly_asserted=True,
        )


def test_model_rejects_invalid_events_without_mutating_history():
    model = _model()
    with pytest.raises(TypeError, match="requires an Event"):
        model.advance(object())

    model.advance(_event(EventKind.DATA, 0, 0, 1))
    model.advance(_event(EventKind.RISE, 0, 1))
    with pytest.raises(ValueError, match="rising event requires low phase"):
        model.advance(_event(EventKind.RISE, 1, 1))

    falling = model.advance(_event(EventKind.FALL, 1, 1))
    assert falling.after_output == 1
    with pytest.raises(ValueError, match="falling event requires high phase"):
        model.advance(_event(EventKind.FALL, 1, 1))

    model.advance(_event(EventKind.ASSERT_RESET, 1, 0))
    with pytest.raises(ValueError, match="reset assertion requires reset=0"):
        model.advance(_event(EventKind.ASSERT_RESET, 0, 0))
    model.advance(_event(EventKind.RELEASE_RESET, 0, 0))
    with pytest.raises(ValueError, match="reset release requires reset=1"):
        model.advance(_event(EventKind.RELEASE_RESET, 0, 0))


def test_checker_accepts_exactly_ordered_before_after_observations():
    checker = EventChecker()
    before = Pins(0, 0, 0, 0)
    after = Pins(1, 0, 1, 1)
    checker.expect(1, "rising_edge_after_settle", before, after)
    checker.consume(_observation(1, "before", "rising_edge_after_settle", before))
    checker.consume(_observation(1, "after", "rising_edge_after_settle", after))
    checker.finish()
    assert checker.completed == 1


@pytest.mark.parametrize(
    "field",
    ["clock", "reset", "auto_in_0", "auto_out_0"],
)
def test_checker_rejects_each_wrong_pin_field(field):
    checker = EventChecker()
    before = Pins(0, 0, 0, 0)
    expected_after = Pins(1, 1, 1, 1)
    checker.expect(1, "settled_event", before, expected_after)
    checker.consume(_observation(1, "before", "settled_event", before))

    wrong_after = replace(
        expected_after,
        **{field: 1 - getattr(expected_after, field)},
    )
    with pytest.raises(AssertionError):
        checker.consume(_observation(1, "after", "settled_event", wrong_after))
    with pytest.raises(AssertionError, match="missing observations"):
        checker.finish()

    checker.consume(_observation(1, "after", "settled_event", expected_after))
    checker.finish()


@pytest.mark.parametrize(
    ("actual_uid", "actual_position", "actual_event"),
    [
        pytest.param(2, "before", "settled_event", id="wrong-uid"),
        pytest.param(1, "after", "settled_event", id="wrong-phase"),
        pytest.param(1, "before", "different_event", id="wrong-event"),
    ],
)
def test_checker_rejects_misaligned_identity_phase_or_event(
    actual_uid, actual_position, actual_event
):
    checker = EventChecker()
    before = Pins(0, 0, 0, 0)
    after = Pins(0, 0, 1, 0)
    checker.expect(1, "settled_event", before, after)

    wrong = _observation(actual_uid, actual_position, actual_event, before)
    with pytest.raises(AssertionError, match="identity/phase"):
        checker.consume(wrong)

    checker.consume(_observation(1, "before", "settled_event", before))
    checker.consume(_observation(1, "after", "settled_event", after))
    checker.finish()


def test_checker_rejects_wrong_actual_output_without_reseeding_expected():
    checker = EventChecker()
    before = Pins(0, 0, 0, 0)
    after = Pins(0, 0, 1, 0)
    checker.expect(1, "data_change_after_settle", before, after)
    checker.consume(_observation(1, "before", "data_change_after_settle", before))

    wrong_after = Pins(0, 0, 1, 1)
    with pytest.raises(AssertionError):
        checker.consume(
            _observation(1, "after", "data_change_after_settle", wrong_after)
        )

    checker.consume(_observation(1, "after", "data_change_after_settle", after))
    checker.finish()


def test_checker_enforces_completion_obligations_and_rejects_duplicates():
    checker = EventChecker()
    with pytest.raises(AssertionError, match="no event completed"):
        checker.finish()

    before = Pins(0, 0, 0, 0)
    after = Pins(0, 0, 0, 0)
    checker.expect(1, "quiet_after_settle", before, after)
    with pytest.raises(AssertionError, match="previous event incomplete"):
        checker.expect(2, "quiet_after_settle", before, after)
    with pytest.raises(AssertionError, match="missing observations"):
        checker.finish()

    checker.consume(_observation(1, "before", "quiet_after_settle", before))
    checker.consume(_observation(1, "after", "quiet_after_settle", after))
    with pytest.raises(AssertionError, match="unexpected or duplicate observation"):
        checker.consume(_observation(1, "after", "quiet_after_settle", after))
    checker.finish()


def test_checker_rejects_missing_pin_field_at_consumption_point():
    checker = EventChecker()
    before = Pins(0, 0, 0, 0)
    after = Pins(0, 0, 0, 0)
    checker.expect(1, "quiet_after_settle", before, after)

    missing_output = SimpleNamespace(
        clock=0,
        reset=0,
        auto_in_0=0,
    )
    with pytest.raises(AssertionError, match="missing observation field: auto_out_0"):
        checker.consume(
            _observation(1, "before", "quiet_after_settle", missing_output)
        )

    checker.consume(_observation(1, "before", "quiet_after_settle", before))
    checker.consume(_observation(1, "after", "quiet_after_settle", after))
    checker.finish()
