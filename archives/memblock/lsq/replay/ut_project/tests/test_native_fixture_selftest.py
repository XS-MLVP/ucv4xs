"""Self-check for the root native DUT fixture lifecycle.

This does not provide DUT functional coverage; it verifies that the fixture
constructs the real LoadQueueReplay package, registers it with the Toffee UT
runtime, declares the requested seed, resets the DUT, and tears down cleanly.
"""

import pytest

from dut.LoadQueueReplay import DUTLoadQueueReplay


@pytest.mark.selftest
def test_native_dut_fixture_lifecycle(native_dut, request):
    assert isinstance(native_dut, DUTLoadQueueReplay)
    assert int(native_dut.reset.value) == 0
    assert native_dut.GetCovMetrics() != 0

    properties = dict(request.node.user_properties)
    requested = request.config.getoption("toffee_ut_seed")
    assert properties.get("toffee_ut_seed") == requested
    native_identities = [value for key, value in request.node.user_properties
                         if key == "toffee_ut_native_dut"]
    assert any(entry.get("class") == "DUTLoadQueueReplay" for entry in native_identities)

    native_dut.Step(1)
