"""Real native DUT scenarios for the six active IntBuffer candidate contracts."""

import pytest

from suites.soc.plic.testbenches.int_buffer.transactions import Delivery, Event, EventKind


def _event(kind, before, after, data=None):
    return Event(kind, before, after, data)


async def _drive(int_buffer_env, events):
    """Emit legal transactions through the API and settle all comparisons."""
    previous_uid = 0
    deliveries = []
    for event in events:
        delivery = await int_buffer_env.perform(event)
        assert isinstance(delivery, Delivery)
        assert delivery.before.uid == delivery.after.uid == previous_uid + 1
        assert delivery.before.position == "before"
        assert delivery.after.position == "after"
        assert delivery.before.sampled_output == event.before
        assert delivery.after.sampled_output == event.after
        previous_uid = delivery.after.uid
        deliveries.append(delivery)
    int_buffer_env.finish()
    return deliveries


@pytest.mark.api
@pytest.mark.scenario("IB-SC-SAMPLE")
async def test_adjacent_rising_edges_sample_binary_input(int_buffer_env):
    """Two adjacent rising edges expose distinct stable input levels."""
    await _drive(int_buffer_env, [
        _event(EventKind.ASSERT_RESET, 0, 0),
        _event(EventKind.RELEASE_RESET, 0, 0),
        _event(EventKind.DATA, 0, 0, 1),
        _event(EventKind.RISE, 0, 1),
        _event(EventKind.DATA, 1, 1, 0),
        _event(EventKind.FALL, 1, 1),
        _event(EventKind.RISE, 1, 0),
    ])


@pytest.mark.api
@pytest.mark.scenario("IB-SC-HOLD")
async def test_static_and_falling_edge_windows_hold_last_sample(int_buffer_env):
    """Opposite input levels remain invisible in static phases and at falling edges."""
    await _drive(int_buffer_env, [
        _event(EventKind.ASSERT_RESET, 0, 0),
        _event(EventKind.RELEASE_RESET, 0, 0),
        _event(EventKind.RISE, 0, 0),
        _event(EventKind.DATA, 0, 0, 1),
        _event(EventKind.FALL, 0, 0),
        _event(EventKind.DATA, 0, 0, 0),
        _event(EventKind.RISE, 0, 0),
        _event(EventKind.FALL, 0, 0),
        _event(EventKind.DATA, 0, 0, 1),
        _event(EventKind.RISE, 0, 1),
        _event(EventKind.DATA, 1, 1, 0),
        _event(EventKind.FALL, 1, 1),
        _event(EventKind.DATA, 1, 1, 1),
        _event(EventKind.RISE, 1, 1),
        _event(EventKind.FALL, 1, 1),
        _event(EventKind.DATA, 1, 1, 0),
    ])


@pytest.mark.api
@pytest.mark.scenario("IB-SC-RESET-ASSERT")
async def test_reset_assertion_clears_without_clock_edge(int_buffer_env):
    """An independent reset assertion clears a previously sampled one."""
    await _drive(int_buffer_env, [
        _event(EventKind.ASSERT_RESET, 0, 0),
        _event(EventKind.RELEASE_RESET, 0, 0),
        _event(EventKind.DATA, 0, 0, 1),
        _event(EventKind.RISE, 0, 1),
        _event(EventKind.ASSERT_RESET, 1, 0),
        _event(EventKind.FALL, 0, 0),
        _event(EventKind.RELEASE_RESET, 0, 0),
        _event(EventKind.DATA, 0, 0, 1),
        _event(EventKind.RISE, 0, 1),
        _event(EventKind.FALL, 1, 1),
        _event(EventKind.ASSERT_RESET, 1, 0),
    ])


@pytest.mark.api
@pytest.mark.scenario("IB-SC-RESET-PRIORITY")
async def test_asserted_reset_wins_across_rising_edges(int_buffer_env):
    """Reset stays asserted over low- and high-data rising-edge samples."""
    await _drive(int_buffer_env, [
        _event(EventKind.ASSERT_RESET, 0, 0),
        _event(EventKind.DATA, 0, 0, 0),
        _event(EventKind.RISE, 0, 0),
        _event(EventKind.FALL, 0, 0),
        _event(EventKind.DATA, 0, 0, 1),
        _event(EventKind.RISE, 0, 0),
    ])


@pytest.mark.api
@pytest.mark.scenario("IB-SC-RESET-RELEASE")
async def test_reset_release_preserves_cleared_output_in_both_phases(int_buffer_env):
    """Releasing reset with high input does not change the cleared output."""
    await _drive(int_buffer_env, [
        _event(EventKind.ASSERT_RESET, 0, 0),
        _event(EventKind.RELEASE_RESET, 0, 0),
        _event(EventKind.DATA, 0, 0, 1),
        _event(EventKind.RISE, 0, 1),
        _event(EventKind.ASSERT_RESET, 1, 0),
        _event(EventKind.RELEASE_RESET, 0, 0),
        _event(EventKind.QUIET, 0, 0),
        _event(EventKind.FALL, 0, 0),
        _event(EventKind.RISE, 0, 1),
        _event(EventKind.FALL, 1, 1),
        _event(EventKind.ASSERT_RESET, 1, 0),
        _event(EventKind.RELEASE_RESET, 0, 0),
        _event(EventKind.QUIET, 0, 0),
    ])


@pytest.mark.api
@pytest.mark.scenario("IB-SC-RESET-FIRST-SAMPLE")
async def test_first_rising_edge_after_release_samples_current_input(int_buffer_env):
    """The first settled rising edge after release samples one and zero controls."""
    await _drive(int_buffer_env, [
        _event(EventKind.ASSERT_RESET, 0, 0),
        _event(EventKind.DATA, 0, 0, 0),
        _event(EventKind.RELEASE_RESET, 0, 0),
        _event(EventKind.DATA, 0, 0, 1),
        _event(EventKind.RISE, 0, 1),
        _event(EventKind.ASSERT_RESET, 1, 0),
        _event(EventKind.FALL, 0, 0),
        _event(EventKind.DATA, 0, 0, 0),
        _event(EventKind.RELEASE_RESET, 0, 0),
        _event(EventKind.RISE, 0, 0),
    ])
