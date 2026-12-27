"""Native startup checks for the registered RXREQ fixture."""

import pytest

from suites.cache.llc.testbenches.rxreq.env import RxreqBundle


@pytest.mark.selftest
def test_native_fixture_smoke(rxreq_native_dut):
    """Use the generated clock and bound native pins before fixture teardown."""
    bundle = RxreqBundle(rxreq_native_dut)
    bundle.claim(rxreq_native_dut.GetXClock(), "clock")
    clock_samples = []
    rxreq_native_dut.StepRis(lambda cycle: clock_samples.append(("rise", cycle, bundle.sample("clock"))))
    rxreq_native_dut.StepFal(lambda cycle: clock_samples.append(("fall", cycle, bundle.sample("clock"))))
    rxreq_native_dut.Step(1)
    # Picker's default full-cycle operation stops on rise.
    assert clock_samples == [("fall", 1, 0), ("rise", 1, 1)]
