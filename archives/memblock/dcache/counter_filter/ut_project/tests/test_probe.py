"""Self-check for the root native_dut fixture (infrastructure only)."""

import pytest

from dut.CounterFilter import DUTCounterFilter


@pytest.mark.selftest
def test_native_dut_fixture_registration(request, native_dut, requested_seed):
    assert isinstance(native_dut, DUTCounterFilter)
    assert native_dut.GetCovMetrics() > 0
    assert native_dut.reset.value == 0
    assert requested_seed == request.config.getoption("--toffee-ut-seed")
    assert ("toffee_ut_seed", requested_seed) in request.node.user_properties
    for name in (
        "CounterFilter_top.CounterFilter.valids_0",
        "CounterFilter_top.CounterFilter.enqPtrExt_0_value",
        "CounterFilter_top.CounterFilter.deqPtrExt_0_value",
    ):
        signal = native_dut.GetInternalSignal(name)
        assert signal is not None, name
        assert signal.value == 0, (name, signal.value)
