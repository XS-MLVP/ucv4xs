"""Register the real native DUT, its transaction environment, and per-case seed."""

from __future__ import annotations

import os

import pytest
from toffee import Scoreboard



@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_call(item):
    """Track the pytest call phase so matrix checks cannot run during cleanup."""
    item._snoop_unit_ut_phase = "call"
    try:
        yield
    finally:
        item._snoop_unit_ut_phase = None


@pytest.fixture(name='snoop_unit_native_dut')
def snoop_unit_native_dut(request, toffee_register_dut):
    """Create, register and unconditionally release one real SnoopUnit DUT."""
    from suites.cache.llc.dut.snoop_unit import DUTSnoopUnitDut
    seed = request.config.getoption("toffee_ut_seed", default=int(os.environ.get("UCV_SEED", "1")))
    verilator_args = [f"+verilator+seed+{seed}"]
    dut = DUTSnoopUnitDut(*verilator_args)
    try:
        toffee_register_dut(dut)
        request.node.user_properties.append(("toffee_ut_seed", seed))
        request.node.user_properties.append(
            ("verilator_args", tuple(verilator_args))
        )
        yield dut
    finally:
        dut.Finish()


@pytest.fixture(name='snoop_unit_ut_check')
def ut_check_fixture(request):
    """Route one matrix cell through Toffee's strict Scoreboard during call."""

    def check(cell, *, expected, actual):
        if not isinstance(cell, str) or not cell.strip():
            raise ValueError("ut_check requires a non-empty matrix cell id")
        if getattr(request.node, "_snoop_unit_ut_phase", None) != "call":
            raise RuntimeError(
                f"ut_check({cell!r}) is only valid during the pytest call phase"
            )
        Scoreboard(cell).check(expected=expected, actual=actual)

    return check


@pytest.fixture(name='snoop_unit_reference_model')
def reference_model_fixture():
    """Per-case isolated independent answer entry (no DUT or shared state).

    Function scope gives every model self-check its own ``ReferenceModel``;
    no state can leak between cases and nothing needs teardown.  The DUT-facing
    ``env`` fixture still owns its own fresh model plus Execution/backend/DUT
    cleanup for real transaction tests.
    """
    from suites.cache.llc.testbenches.snoop_unit.env import ReferenceModel, SnoopUnitEnv
    return ReferenceModel()


@pytest.fixture(name='snoop_unit_env')
async def env_fixture(request, snoop_unit_native_dut, snoop_unit_ut_check):
    """Open one SnoopUnit environment; release Execution, backend, then DUT.

    Self-check nodes use auxiliary groups with ``capture=False`` so their hits
    never enter the formal DUT functional coverage collection.
    """
    from suites.cache.llc.testbenches.snoop_unit.coverage import CoverageModel
    from suites.cache.llc.testbenches.snoop_unit.env import ReferenceModel, SnoopUnitEnv
    capture = request.node.get_closest_marker("selftest") is None
    coverage = CoverageModel(capture=capture)
    environment = SnoopUnitEnv(snoop_unit_native_dut, coverage=coverage, ut_check=snoop_unit_ut_check)
    try:
        await environment.open()
        yield environment
    finally:
        await environment.close()
