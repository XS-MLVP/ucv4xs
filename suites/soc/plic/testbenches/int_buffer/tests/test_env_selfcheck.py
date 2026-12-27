"""Native binding and environment facility checks."""

from dataclasses import replace
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from suites.soc.plic.testbenches.int_buffer.checker import EventChecker
from suites.soc.plic.testbenches.int_buffer.env import IntBufferBundle
from suites.soc.plic.testbenches.int_buffer.transactions import Delivery, Event, EventKind, Observation, Pins


@pytest.mark.selftest
@pytest.mark.envcheck
def test_reset_asserted_at_first_evaluation(int_buffer_first_reset_observation):
    """Check the zero output before any clock sampling edge."""
    assert int_buffer_first_reset_observation == Pins(0, 1, 1, 0)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_transaction_contract_rejects_malformed_values():
    with pytest.raises(TypeError):
        Event(EventKind.DATA, 0)
    with pytest.raises(ValueError, match="unknown event kind"):
        Event("rise", 0, 0)
    with pytest.raises(ValueError, match="before must be binary"):
        Event(EventKind.DATA, 2, 0, 1)
    with pytest.raises(ValueError, match="data event requires a binary level"):
        Event(EventKind.DATA, 0, 0)
    with pytest.raises(ValueError, match="only data events carry a level"):
        Event(EventKind.RISE, 0, 0, 1)
    with pytest.raises(ValueError, match="clock must be binary"):
        Pins(2, 0, 0, 0)

    before = Observation(1, "before", "quiet_after_settle", Pins(0, 0, 0, 0))
    after = Observation(1, "after", "quiet_after_settle", Pins(0, 0, 0, 0))
    delivery = Delivery(before, after)
    with pytest.raises(AttributeError):
        delivery.after = before
    with pytest.raises(ValueError, match="share event identity"):
        Delivery(before, Observation(2, "after", "quiet_after_settle", Pins(0, 0, 0, 0)))


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_environment_rejects_invalid_event_operations(int_buffer_env):
    with pytest.raises(TypeError, match="requires an Event"):
        await int_buffer_env.perform(object())

    rising = await int_buffer_env.perform(Event(EventKind.RISE, 0, 0))
    assert (rising.before.pins.phase, rising.after.pins.phase) == ("low", "high")
    with pytest.raises(ValueError, match="rising event requires low phase"):
        await int_buffer_env.perform(Event(EventKind.RISE, 0, 0))

    falling = await int_buffer_env.perform(Event(EventKind.FALL, 0, 0))
    assert (falling.before.pins.phase, falling.after.pins.phase) == ("high", "low")
    assertion = await int_buffer_env.perform(Event(EventKind.ASSERT_RESET, 0, 0))
    with pytest.raises(ValueError, match="reset already asserted"):
        await int_buffer_env.perform(Event(EventKind.ASSERT_RESET, 0, 0))
    release = await int_buffer_env.perform(Event(EventKind.RELEASE_RESET, 0, 0))
    with pytest.raises(ValueError, match="release requires asserted reset"):
        await int_buffer_env.perform(Event(EventKind.RELEASE_RESET, 0, 0))

    assert assertion.after.uid + 1 == release.before.uid
    int_buffer_env.finish()


@pytest.mark.selftest
@pytest.mark.envcheck
def test_bundle_ownership(int_buffer_native_dut):
    bundle = IntBufferBundle(int_buffer_native_dut)
    assert bundle.read() == (0, 0, 0, 0)
    clock_owner, driver_owner = object(), object()
    bundle.claim(clock_owner, "clock")
    bundle.claim(driver_owner, "auto_in_0", "reset")
    with pytest.raises(ValueError, match="claim conflict"):
        bundle.claim(object(), "reset")
    with pytest.raises(ValueError, match="not a writable input"):
        bundle.claim(object(), "auto_out_0")
    with pytest.raises(ValueError, match="unowned input"):
        bundle.write(clock_owner, "reset", 1)
    with pytest.raises(ValueError, match="already has"):
        IntBufferBundle(int_buffer_native_dut)
    with pytest.raises(ValueError, match="missing native XData field: clock"):
        IntBufferBundle(SimpleNamespace())


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.scenario("IB-SC-RESET-ASSERT")
async def test_environment_phase_delivery(int_buffer_env, monkeypatch):
    """Observe separated data, clock and reset events through the live agent."""
    sampler = Mock(wraps=int_buffer_env._coverage.sample_snapshot)
    monkeypatch.setattr(int_buffer_env._coverage, "sample_snapshot", sampler)
    with pytest.raises(ValueError, match="falling event requires high phase"):
        await int_buffer_env.perform(Event(EventKind.FALL, 0, 0))

    data_low = await int_buffer_env.perform(Event(EventKind.DATA, 0, 0, 1))
    rise = await int_buffer_env.perform(Event(EventKind.RISE, 0, 1))
    data_high = await int_buffer_env.perform(Event(EventKind.DATA, 1, 1, 0))
    assert_high = await int_buffer_env.perform(Event(EventKind.ASSERT_RESET, 1, 0))
    release_high = await int_buffer_env.perform(Event(EventKind.RELEASE_RESET, 0, 0))
    data_high_again = await int_buffer_env.perform(Event(EventKind.DATA, 0, 0, 1))
    fall = await int_buffer_env.perform(Event(EventKind.FALL, 0, 0))
    rise_again = await int_buffer_env.perform(Event(EventKind.RISE, 0, 1))
    fall_again = await int_buffer_env.perform(Event(EventKind.FALL, 1, 1))
    assert_low = await int_buffer_env.perform(Event(EventKind.ASSERT_RESET, 1, 0))
    release_low = await int_buffer_env.perform(Event(EventKind.RELEASE_RESET, 0, 0))

    assert data_low.before.pins == Pins(0, 0, 0, 0)
    assert data_low.after.pins == Pins(0, 0, 1, 0)
    assert rise.before.pins.clock == 0 and rise.after.pins.clock == 1
    assert fall.before.pins.clock == 1 and fall.after.pins.clock == 0
    for delivery in (data_low, assert_low, release_low):
        assert delivery.before.pins.clock == delivery.after.pins.clock == 0
    for delivery in (data_high, assert_high, release_high, data_high_again):
        assert delivery.before.pins.clock == delivery.after.pins.clock == 1
    for assertion, release in ((assert_high, release_high), (assert_low, release_low)):
        assert (assertion.before.pins.reset, assertion.after.pins.reset) == (0, 1)
        assert (assertion.before.pins.auto_out_0, assertion.after.pins.auto_out_0) == (1, 0)
        assert (release.before.pins.reset, release.after.pins.reset) == (1, 0)
        assert release.before.pins.auto_out_0 == release.after.pins.auto_out_0 == 0

    deliveries = (
        data_low, rise, data_high, assert_high, release_high, data_high_again,
        fall, rise_again, fall_again, assert_low, release_low,
    )
    assert sampler.call_count == len(deliveries)
    for uid, (delivery, call) in enumerate(zip(deliveries, sampler.call_args_list), start=1):
        snapshot, = call.args
        actual = delivery.after.pins
        assert delivery.before.uid == delivery.after.uid == uid
        assert snapshot.event_id == str(uid)
        assert (snapshot.event, snapshot.phase) == (delivery.after.event, actual.phase)
        assert (snapshot.clock, snapshot.reset, snapshot.auto_in_0, snapshot.auto_out_0) == (
            actual.clock, actual.reset, actual.auto_in_0, actual.auto_out_0
        )
        assert snapshot.previous_output == delivery.before.pins.auto_out_0
        assert snapshot.comparison_checked
    int_buffer_env.finish()


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_environment_rejects_malformed_delivery(int_buffer_env):
    """Inject single faults at the checker boundary using a real pin capture."""
    delivery = await int_buffer_env.perform(Event(EventKind.DATA, 0, 0, 1))
    before, after = delivery.before, delivery.after
    checker = EventChecker()
    with pytest.raises(AssertionError, match="no event completed"):
        checker.finish()

    expected_before = Pins(0, 0, 0, 0)
    expected_after = Pins(0, 0, 1, 0)
    checker.expect(1, EventKind.DATA.value, expected_before, expected_after)
    missing = SimpleNamespace(clock=before.pins.clock, reset=before.pins.reset,
                              auto_in_0=before.pins.auto_in_0)
    with pytest.raises(AssertionError, match="missing observation field: auto_out_0"):
        checker.consume(replace(before, pins=missing))
    with pytest.raises(AssertionError, match="identity/phase"):
        checker.consume(after)
    checker.consume(before)
    with pytest.raises(AssertionError, match="identity/phase"):
        checker.consume(before)
    with pytest.raises(AssertionError, match="previous event incomplete"):
        checker.expect(2, EventKind.DATA.value, expected_before, expected_after)
    with pytest.raises(AssertionError, match="missing observations"):
        checker.finish()

    checker.consume(after)
    with pytest.raises(AssertionError, match="unexpected or duplicate observation"):
        checker.consume(after)
    checker.finish()
    int_buffer_env.finish()


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_checker_rejects_wrong_actual_output(int_buffer_env):
    """A wrong observed output is rejected at the planned comparison point."""
    delivery = await int_buffer_env.perform(Event(EventKind.DATA, 0, 0, 1))
    checker = EventChecker()
    checker.expect(
        1,
        EventKind.DATA.value,
        Pins(0, 0, 0, 0),
        Pins(0, 0, 1, 1),
    )
    checker.consume(delivery.before)
    with pytest.raises(AssertionError):
        checker.consume(delivery.after)
    with pytest.raises(AssertionError, match="missing observations"):
        checker.finish()
    int_buffer_env.finish()


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.scenario("IB-SC-SAMPLE")
async def test_environment_rejects_wrong_expected_output(int_buffer_env, monkeypatch):
    """The history model rejects a planned value inconsistent with its inputs."""
    sampler = Mock(wraps=int_buffer_env._coverage.sample_snapshot)
    monkeypatch.setattr(int_buffer_env._coverage, "sample_snapshot", sampler)
    await int_buffer_env.perform(Event(EventKind.DATA, 0, 0, 1))
    with pytest.raises(AssertionError, match="auto_out_0"):
        await int_buffer_env.perform(Event(EventKind.RISE, 0, 0))
    assert sampler.call_count == 1
    int_buffer_env.finish()
