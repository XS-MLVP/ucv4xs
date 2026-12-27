"""Register the Decoupled2LCredit testbench fixtures."""

from __future__ import annotations

import os

import pytest



def pytest_configure(config):
    config.addinivalue_line("markers", "modelcheck: reference-plan self-check")
    config.addinivalue_line("markers", "cold_start: start the agent before the fixture advances the DUT")
    config.addinivalue_line("markers", "reference_windows(windows): freeze scenario windows before native setup")
    config.addinivalue_line("markers", "envcheck: real DUT environment controls")


@pytest.fixture(scope="function")
def decoupled2_l_credit_reference_plan():
    """Build a fresh ReferencePlan from caller-supplied PlannedWindow inputs."""
    from suites.cache.l2.testbenches.decoupled2_l_credit.model import ReferencePlan

    return ReferencePlan


@pytest.fixture
def decoupled2_l_credit_planned_env(request, decoupled2_l_credit_reference_plan):
    """Freeze the case's declared windows before the native fixture drives reset."""
    declaration = request.node.get_closest_marker("reference_windows")
    if declaration is None:
        raise ValueError("planned_env requires a reference_windows declaration")
    plan = decoupled2_l_credit_reference_plan(*declaration.args)
    return plan, request.getfixturevalue('decoupled2_l_credit_env')


@pytest.fixture
def decoupled2_l_credit_ut_seed(pytestconfig) -> int:
    """Use the runner's seed for the stimulus generator and native constructor."""
    requested_seed = pytestconfig.getoption("toffee_ut_seed", default=int(os.environ.get("UCV_SEED", "1")))
    if requested_seed is not None:
        return requested_seed
    return int(os.environ.get("UCV_SEED", os.environ.get("TOFFEE_UT_SEED", "1")))


@pytest.fixture
def decoupled2_l_credit_native_dut(request, toffee_register_dut, decoupled2_l_credit_ut_seed):
    """Own one native instance per test, including during failed setup."""
    from suites.cache.l2.dut.decoupled2_l_credit import DUTDecoupled2LCreditDut
    argv = ["decoupled2_l_credit", f"+verilator+seed+{decoupled2_l_credit_ut_seed}"]
    dut = DUTDecoupled2LCreditDut(argv)
    request.addfinalizer(dut.Finish)
    toffee_register_dut(dut)
    request.node.user_properties.append(("toffee_ut_seed", decoupled2_l_credit_ut_seed))
    print(f"{type(dut).__name__} constructor argv={argv!r}")

    dut.InitClock("clock")
    if request.node.get_closest_marker("cold_start") is not None:
        return dut

    dut.io_in_valid.value = 0
    dut.io_out_lcrdv.value = 0
    dut.io_state_state.value = 0
    dut.reset.value = 1
    dut.Step(1)
    dut.reset.value = 0

    # The dependent environment owns Execution, components, and Backend teardown
    # before pytest runs this fixture's finalizer for the native DUT.
    return dut


@pytest.fixture
def decoupled2_l_credit_env(decoupled2_l_credit_native_dut, request):
    """Expose the single clock/driver/monitor environment for this DUT."""
    from suites.cache.l2.testbenches.decoupled2_l_credit.env import CreditAgent

    return CreditAgent(decoupled2_l_credit_native_dut, capture=request.node.get_closest_marker("selftest") is None)
