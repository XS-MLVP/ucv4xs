"""Root fixture registration for the mem_unit ToffeeUT project."""

from __future__ import annotations

import os

import pytest
from toffee import Scoreboard, ScoreboardMismatch



_PHASE = {"nodeid": None, "name": None}


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_setup(item):
    _PHASE.update(nodeid=item.nodeid, name="setup")
    try:
        yield
    finally:
        _PHASE.update(nodeid=item.nodeid, name=None)


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_call(item):
    _PHASE.update(nodeid=item.nodeid, name="call")
    try:
        yield
    finally:
        _PHASE.update(nodeid=item.nodeid, name=None)


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_teardown(item, nextitem):
    _PHASE.update(nodeid=item.nodeid, name="teardown")
    try:
        yield
    finally:
        _PHASE.update(nodeid=item.nodeid, name=None)


@pytest.fixture
def mem_unit_ut_check(request):
    """Strict call-phase comparison through Toffee's Scoreboard."""
    nodeid = request.node.nodeid
    results: dict[str, str] = {}
    recorded = False

    def check(cell: str, *, expected, actual):
        nonlocal recorded
        if not isinstance(cell, str) or not cell.strip():
            raise ValueError("ut_check requires a non-empty matrix cell")
        if _PHASE["nodeid"] != nodeid or _PHASE["name"] != "call":
            raise RuntimeError("ut_check may only be called during the pytest call phase")
        try:
            result = Scoreboard(cell).check(expected=expected, actual=actual)
        except ScoreboardMismatch:
            results[cell] = "FAIL"
            if not recorded:
                request.node.user_properties.append(("comparisons", results))
                recorded = True
            raise
        results[cell] = "PASS"
        if not recorded:
            request.node.user_properties.append(("comparisons", results))
            recorded = True
        return result

    yield check


@pytest.fixture
def mem_unit_native_dut(request, toffee_register_dut):
    """Own and register this test's compiled mem_unit DUT before reset or drive."""
    from suites.cache.llc.dut.mem_unit import DUTMemUnitDut
    seed = request.config.getoption("toffee_ut_seed", default=int(os.environ.get("UCV_SEED", "1")))
    # Keep the native default dumpfile out of the suite root.
    request.getfixturevalue("monkeypatch").chdir(request.getfixturevalue("tmp_path"))
    dut = DUTMemUnitDut(f"+verilator+seed+{seed}")
    try:
        toffee_register_dut(dut)
        request.node.user_properties.append(("toffee_ut_seed", seed))
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
async def mem_unit_env(request, mem_unit_native_dut, mem_unit_ut_check):
    """Provide the bound transaction environment on one shared Execution.

    Release order is monitor -> Execution -> backend -> DUT: the environment
    closes its monitor and Execution before closing the backend, and
    ``native_dut`` calls ``Finish()`` after this fixture tears down.

    Formal functional coverage observation is enabled for real-DUT functional
    cases only; ``selftest``/``envcheck``/``modelcheck`` cases must not
    contribute to formal functional coverage.
    """
    from suites.cache.llc.testbenches.mem_unit.env import MemUnitEnv
    is_selftest = bool(request.node.get_closest_marker("selftest"))
    mem_env = MemUnitEnv(mem_unit_native_dut, check=mem_unit_ut_check, coverage=not is_selftest)
    async with mem_env:
        yield mem_env


@pytest.fixture
def mem_unit_model():
    """Provide the per-case independent answer entry for ``mem_unit``.

    Every case gets a fresh ``MemUnitModel`` inside its own scope, so slot,
    bypass and arbiter state cannot leak between cases; leaving the fixture
    (normal return or body error) resets the model and drops its state.
    """
    from suites.cache.llc.testbenches.mem_unit.model import ModelChecker, ModelScope
    with ModelScope() as instance:
        yield instance


@pytest.fixture
def mem_unit_model_checker(mem_unit_model, mem_unit_ut_check):
    """Bind the per-case independent model to the framework ``ut_check``."""
    from suites.cache.llc.testbenches.mem_unit.model import ModelChecker, ModelScope
    return ModelChecker(check=mem_unit_ut_check, model=mem_unit_model)
