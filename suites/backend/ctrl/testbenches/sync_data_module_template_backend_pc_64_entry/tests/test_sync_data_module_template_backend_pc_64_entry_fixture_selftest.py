"""Fixture self-check: the root fixture owns a real, registered native DUT.

This is infrastructure evidence, not DUT functional credit.  It proves the
root `conftest.py` fixture instantiates the compiled picker model, declares
the requested seed, can advance the native clock and is torn down cleanly.
"""


import pytest


@pytest.mark.selftest
def test_native_dut_fixture_is_real(sync_data_module_template_backend_pc_64_entry__native_dut, request):
    native_dut = sync_data_module_template_backend_pc_64_entry__native_dut
    assert type(native_dut).__name__ == "DUTSyncDataModuleTemplate_BackendPC_64entry"
    assert native_dut.GetSimulator() == "verilator"
    for method in ("GetXClock", "SetCoverage", "GetCovMetrics", "Finish"):
        assert callable(getattr(native_dut, method))

    declared = [value for key, value in request.node.user_properties if key == "toffee_ut_seed"]
    assert declared == [request.config.getoption("--toffee-ut-seed")]

    native_dut.Step(2)
