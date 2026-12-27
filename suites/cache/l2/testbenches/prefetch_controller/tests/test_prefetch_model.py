"""Check the offline model against the fixed answers in the verification spec."""

from dataclasses import replace
from types import SimpleNamespace

import pytest
from toffee import ScoreboardMismatch

from suites.cache.l2.testbenches.prefetch_controller import checker as checker_module
from suites.cache.l2.testbenches.prefetch_controller.env.monitor import PrefetchMonitor
from suites.cache.l2.testbenches.prefetch_controller.transactions import Degrees, FeedbackFrame, InputSample, ResetTransition, SampleTime, Snapshot


pytestmark = [pytest.mark.selftest, pytest.mark.modelcheck]

# Verification spec, "后续模型自检的固定答案". These are plan inputs and hand-written
# observations of the facility. The uniform degree frame is RTL2Spec characterization.
Z = FeedbackFrame(0, (0, 0, 0, 0), (0, 0, 0, 0))
M = FeedbackFrame(1, (1, 0, 1, 0), (0x0000, 0x8001, 0xFFFF, 0x1234))
D = FeedbackFrame(1, (0, 0, 0, 0), (0, 0, 0, 0))
EVENTS = (ResetTransition(True), Z, ResetTransition(False), M,
          ResetTransition(True), ResetTransition(False), D)
DEGREES_01 = Degrees(stream=1, stride=1, berti=1, sms=1, vbop=1, pbop=1)


def snapshot(uid, frame, low, stable, *, rising=None):
    """Package table cells given as (half-tick, observation order, reset)."""
    low_tick, low_order, low_reset = low
    stable_tick, stable_order, stable_reset = stable
    before = InputSample(SampleTime(low_tick, 1, low_order), 0, low_reset, frame)
    after = InputSample(SampleTime(stable_tick, 1, stable_order), int(rising is not None),
                        stable_reset, frame)
    if rising is None:
        return Snapshot(uid, before, after, DEGREES_01)
    rise_tick, rise_order, rise_reset = rising
    rise = SampleTime(rise_tick, 0, rise_order)
    return Snapshot(uid, before, after, DEGREES_01, rise, InputSample(rise, 1, rise_reset, frame))


OBSERVED = (
    snapshot(0, Z, (0, 1, 0), (0, 2, 1)),
    snapshot(1, Z, (0, 3, 1), (1, 5, 1), rising=(1, 4, 1)),
    snapshot(2, Z, (2, 6, 1), (2, 7, 0)),
    snapshot(3, M, (2, 8, 0), (3, 10, 0), rising=(3, 9, 0)),
    snapshot(4, M, (4, 11, 0), (4, 12, 1)),
    snapshot(5, M, (4, 13, 1), (4, 14, 0)),
    snapshot(6, D, (4, 15, 0), (5, 17, 0), rising=(5, 16, 0)),
)


def assert_balanced(checker):
    result = checker.finish()
    assert (result.offered, result.arrivals_checked, result.output_frames_compared,
            result.degree_fields_compared) == (7, 7, 7, 42)
    assert checker.checked_uids == (0, 1, 2, 3, 4, 5, 6)
    names = ("stream", "stride", "berti", "sms", "vbop", "pbop")
    assert checker.compared_fields == dict.fromkeys((0, 1, 2, 3, 4, 5, 6), names)


def test_seven_event_fixed_answers(prefetch_controller_model_check):
    obligations, checker = prefetch_controller_model_check(EVENTS)
    assert tuple(plan.event for plan in obligations) == EVENTS
    assert tuple(
        (plan.uid, plan.feedback, plan.reset_before, plan.reset_after, plan.expects_rising_edge)
        for plan in obligations
    ) == (
        (0, Z, 0, 1, False),
        (1, Z, 1, 1, True),
        (2, Z, 1, 0, False),
        (3, M, 0, 0, True),
        (4, M, 0, 1, False),
        (5, M, 1, 0, False),
        (6, D, 0, 0, True),
    )
    for observation in OBSERVED:
        checker.observe(observation)
    assert checker.snapshots == OBSERVED
    assert_balanced(checker)


@pytest.mark.parametrize("payload", [
    pytest.param((0x0000, 0, 0xFFFF, 0x1234), id="zero-invalid-lane"),
    pytest.param((0x0000, 0x1234, 0xFFFF, 0x8001), id="swap-invalid-lanes"),
])
def test_checker_rejects_wrong_raw_lane_payload(prefetch_controller_model_check, payload):
    _, checker = prefetch_controller_model_check(EVENTS)
    for observation in OBSERVED[:3]:
        checker.observe(observation)
    observed = OBSERVED[3]
    faulty = replace(observed.edge_inputs, feedback=replace(M, latency=payload))
    with pytest.raises(ScoreboardMismatch, match="latency"):
        checker.observe(replace(observed, edge_inputs=faulty))
    for observation in OBSERVED[3:]:
        checker.observe(observation)
    assert_balanced(checker)


@pytest.mark.parametrize('uid,change,error,message', [
    pytest.param(4, {"stable": replace(OBSERVED[4].stable, feedback=Z)},
                 ScoreboardMismatch, "training", id="clear-feedback-on-reset"),
    pytest.param(5, {"stable": InputSample(SampleTime(5, 1, 14), 0, 0, M)},
                 AssertionError, "uid=5: invalid sampling phase", id="advance-reset-half-tick"),
    pytest.param(5, {"before": InputSample(SampleTime(4, 1, 12), 0, 1, M)},
                 AssertionError, "uid=5: observations out of order between snapshots",
                 id="reuse-observation-order"),
])
def test_checker_rejects_wrong_async_reset_observations(prefetch_controller_model_check, uid, change, error, message):
    _, checker = prefetch_controller_model_check(EVENTS)
    for observation in OBSERVED[:uid]:
        checker.observe(observation)
    with pytest.raises(error, match=message):
        checker.observe(replace(OBSERVED[uid], **change))
    for observation in OBSERVED[uid:]:
        checker.observe(observation)
    assert_balanced(checker)


def sample_synthetic_degrees(pins):
    """Exercise the production sampler with synthetic named pins at reset UID 0."""
    values = dict(clock=0, reset=0, training=0, valid_0=0, valid_1=0, valid_2=0, valid_3=0,
                  latency_0=0, latency_1=0, latency_2=0, latency_3=0, **pins)

    def read(*names):
        return tuple(values[name] for name in names)

    monitor = PrefetchMonitor(SimpleNamespace(read=read), SimpleNamespace(GetHalfTick=lambda: 0))
    event = SimpleNamespace(tick=0, delta=1)
    before = monitor.input_at(event)
    values["reset"] = 1
    return monitor._stable_snapshot(0, before, event)


@pytest.mark.parametrize('pins,expected,swapped', [
    pytest.param(
        {"stream": 0, "stride": 1, "berti": 2, "sms": 3, "vbop": 0, "pbop": 1},
        Degrees(stream=0, stride=1, berti=2, sms=3, vbop=0, pbop=1),
        "stride", id="frame-1-stream-stride",
    ),
    pytest.param(
        {"stream": 0, "stride": 0, "berti": 0, "sms": 0, "vbop": 1, "pbop": 1},
        Degrees(stream=0, stride=0, berti=0, sms=0, vbop=1, pbop=1),
        "vbop", id="frame-2-stream-vbop",
    ),
])
def test_checker_compares_degrees_by_name(prefetch_controller_model_check, monkeypatch, pins, expected, swapped):
    # Test-only expected values distinguish names and both bits. They have no hardware claim.
    with monkeypatch.context() as patch:
        patch.setattr(checker_module, "CHARACTERIZED_DEGREES", expected)
        _, checker = prefetch_controller_model_check(EVENTS)

    faulty_pins = pins | {"stream": pins[swapped], swapped: pins["stream"]}
    with pytest.raises(ScoreboardMismatch, match="stream") as mismatch:
        checker.observe(sample_synthetic_degrees(faulty_pins))
    assert swapped in str(mismatch.value)
    assert checker.compared_fields == {}
    checker.observe(sample_synthetic_degrees(pins))
    assert checker.compared_fields == {0: ("stream", "stride", "berti", "sms", "vbop", "pbop")}


def test_checker_reports_missing_final_event(prefetch_controller_model_check):
    _, checker = prefetch_controller_model_check(EVENTS)
    for observation in OBSERVED[:6]:
        checker.observe(observation)
    with pytest.raises(AssertionError, match=r"missing arrivals \[6\], missing degree comparisons \[6\]"):
        checker.finish()
    checker.observe(OBSERVED[6])
    assert_balanced(checker)


def test_checker_reports_final_output_debt_after_arrival(prefetch_controller_model_check):
    _, checker = prefetch_controller_model_check(EVENTS)
    for observation in OBSERVED[:6]:
        checker.observe(observation)
    faulty = replace(OBSERVED[6], degrees=replace(DEGREES_01, pbop=3))
    with pytest.raises(ScoreboardMismatch, match="pbop"):
        checker.observe(faulty)
    with pytest.raises(AssertionError, match=r"missing arrivals \[\], missing degree comparisons \[6\]"):
        checker.finish()
    checker.observe(OBSERVED[6])
    assert_balanced(checker)
