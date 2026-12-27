"""Self-check the PrefetchReceiver environment against the native fixture."""

import pytest

from suites.cache.l2.testbenches.prefetch_receiver.env import PrefetchReceiverAgent, PrefetchReceiverBundle, PrefetchReceiverMonitor
from suites.cache.l2.testbenches.prefetch_receiver.transactions import WindowInputs, WindowOutputs


pytestmark = [pytest.mark.selftest, pytest.mark.envcheck]

# Fixed characterization vectors from the design spec's CK-COVER-CONCURRENT
# table (first three rows). The expected fields never come from a DUT sample.
_FIRST = WindowInputs(1, 1, 0x0123800000010055, 0x01)
_FIRST_EXPECTED = WindowOutputs(1, 0x80000001, 0x001, 0x01)
_WITHDRAWN = WindowInputs(0, 1, 0x4567400000024082, 0x12)
_WITHDRAWN_EXPECTED = WindowOutputs(0, 0x40000002, 0x102, 0x12)
_REOPENED = WindowInputs(1, 1, 0xABCD2000000480FF, 0x03)
_REOPENED_EXPECTED = WindowOutputs(1, 0x20000004, 0x203, 0x03)


def test_native_bundle_claim(prefetch_receiver_native_dut):
    first = PrefetchReceiverBundle(prefetch_receiver_native_dut)
    second = PrefetchReceiverBundle(prefetch_receiver_native_dut)
    owner = object()
    assert len(first.claim_inputs(owner)) == 4
    try:
        with pytest.raises(RuntimeError, match="already claimed"):
            second.claim_inputs(object())
        with pytest.raises(RuntimeError, match="another owner"):
            second.release_inputs(object())
    finally:
        first.release_inputs(owner)
    assert len(second.claim_inputs(owner)) == 4
    second.release_inputs(owner)


async def test_native_checked_windows(prefetch_receiver_env):
    for index, (request, expected) in enumerate((
        (_FIRST, _FIRST_EXPECTED),
        (_WITHDRAWN, _WITHDRAWN_EXPECTED),
        (_REOPENED, _REOPENED_EXPECTED),
    )):
        window = await prefetch_receiver_env.check_window(request, expected=expected)
        assert window.index == index
        assert window.inputs == request
        assert window.observed == expected

    report = prefetch_receiver_env.coverage_report()
    assert report["COV-VALID"]["samples"] == 3
    assert report["COV-SOURCE"]["samples"] == 3
    assert report["COV-CONCURRENT"]["points"][0]["counts"] == {
        "11_to_01": 1, "01_to_11": 1, "11_to_10": 0, "10_to_11": 0,
    }


@pytest.mark.parametrize("field", WindowOutputs._fields)
async def test_native_rejects_each_stale_output_field(prefetch_receiver_env, field):
    await prefetch_receiver_env.check_window(_FIRST, expected=_FIRST_EXPECTED)
    wrong = _WITHDRAWN_EXPECTED._replace(**{field: getattr(_FIRST_EXPECTED, field)})

    with pytest.raises(AssertionError, match=rf"^Window 1 output {field}: expected"):
        await prefetch_receiver_env.check_window(_WITHDRAWN, expected=wrong)

    assert prefetch_receiver_env.coverage_report()["COV-VALID"]["samples"] == 1
    recovered = await prefetch_receiver_env.check_window(_REOPENED, expected=_REOPENED_EXPECTED)
    assert recovered.index == 2
    report = prefetch_receiver_env.coverage_report()
    assert report["COV-VALID"]["samples"] == 2
    assert report["COV-CONCURRENT"]["samples"] == 0


async def test_native_rejects_stale_snapshot(prefetch_receiver_native_dut, monkeypatch):
    capture_window = PrefetchReceiverMonitor.capture
    snapshots = []

    def replay_first_window(monitor, index):
        # Capture the second real stable window too, but deliver the old snapshot.
        snapshots.append(capture_window(monitor, index))
        return snapshots[0]

    monkeypatch.setattr(PrefetchReceiverMonitor, "capture", replay_first_window)
    async with PrefetchReceiverAgent(prefetch_receiver_native_dut, capture=False).run() as prefetch_receiver_env:
        await prefetch_receiver_env.check_window(_FIRST, expected=_FIRST_EXPECTED)
        with pytest.raises(AssertionError, match=r"^Window 1: monitor returned stale window 0$"):
            await prefetch_receiver_env.check_window(_WITHDRAWN, expected=_WITHDRAWN_EXPECTED)
        assert snapshots[1].inputs == _WITHDRAWN
        assert prefetch_receiver_env.coverage_report()["COV-VALID"]["samples"] == 1


async def test_native_requires_complete_expected(prefetch_receiver_env):
    with pytest.raises(TypeError, match="expected must be WindowOutputs with all four fields"):
        await prefetch_receiver_env.check_window(_FIRST, expected=_FIRST_EXPECTED[:3])
    assert prefetch_receiver_env.coverage_report()["COV-VALID"]["samples"] == 0
    assert (await prefetch_receiver_env.check_window(_FIRST, expected=_FIRST_EXPECTED)).index == 0


async def test_native_releases_after_comparison_failure(prefetch_receiver_native_dut):
    failing = PrefetchReceiverAgent(prefetch_receiver_native_dut, capture=False)
    wrong = _FIRST_EXPECTED._replace(tag=0)
    with pytest.raises(AssertionError, match=r"^Window 0 output tag: expected"):
        async with failing.run():
            await failing.check_window(_FIRST, expected=wrong)

    with pytest.raises(RuntimeError, match="Agent is not running"):
        await failing.check_window(_FIRST, expected=_FIRST_EXPECTED)
    async with PrefetchReceiverAgent(prefetch_receiver_native_dut, capture=False).run() as fresh:
        window = await fresh.check_window(_WITHDRAWN, expected=_WITHDRAWN_EXPECTED)
        assert window.index == 0
        assert window.observed == _WITHDRAWN_EXPECTED
