"""Register function-scoped CoupledL2 fixtures."""

import os

import pytest


@pytest.fixture
def coupled_l2_registered_coupled(pytestconfig, toffee_register_dut, record_property):
    """Register a fresh CoupledL2 before its first evaluation."""
    from suites.cache.l2.dut.coupled_l2 import DUTCoupledL2Dut
    from suites.cache.l2.dut.coupled_l2.libUT_CoupledL2Dut import StringVector

    seed = pytestconfig.getoption("toffee_ut_seed", default=int(os.environ.get("UCV_SEED", "1")))
    if seed is None:
        seed = 1
    argv = StringVector()
    argv.push_back(f"+verilator+seed+{seed}")
    dut = DUTCoupledL2Dut(argv)
    try:
        toffee_register_dut(dut)
        record_property("toffee_ut_seed", seed)
        record_property("native_verilator_seed_arg", argv[0])

        # Hold all interface traffic and the auxiliary clock inactive at startup.
        port = dut.GetXPort()
        for name in port.GetKeys():
            pin = port[name]
            if pin.IsInIO():
                pin.ImmSet(0)

        dut.InitClock("clock")
        dut.GetXClock().default_stop_on_rise(False)
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
def coupled_l2_native_dut(request, coupled_l2_registered_coupled, record_property):
    """Apply the selected startup sequence after waveform registration."""
    dut = coupled_l2_registered_coupled
    mode = getattr(request, "param", None)
    if mode == "parent_pre_eval_low":
        assert dut.GetXClock().GetHalfTick() == 0
        assert dut.reset.value == dut.clock.value == 0
        dut.RefreshComb()
        assert dut.GetXClock().GetHalfTick() == 0
        assert dut.reset.value == dut.clock.value == 0
        record_property("simulation_initial_reset", 0)
    if mode in ("parent_reset", "parent_pre_eval_low"):
        yield dut
        return
    dut.reset.ImmSet(1)
    # Local startup only. The system reset and transaction recovery contract is OPEN-004.
    dut.Step(4)
    dut.reset.ImmSet(0)
    dut.RefreshComb()
    yield dut


@pytest.fixture
def coupled_l2_reference_model():
    """Provide a fresh independent oracle, with no native DUT dependency."""
    from suites.cache.l2.testbenches.coupled_l2.model import CoupledL2IdleModel

    return CoupledL2IdleModel()


@pytest.fixture
def coupled_l2_env(coupled_l2_native_dut, request, coupled_l2_reference_model):
    """Register the transaction environment around the accepted native fixture."""
    from suites.cache.l2.testbenches.coupled_l2.env import CoupledL2Env

    environment = CoupledL2Env(
        coupled_l2_native_dut,
        capture=request.node.get_closest_marker("selftest") is None,
        model=coupled_l2_reference_model,
    )
    try:
        yield environment
    finally:
        environment.close()
