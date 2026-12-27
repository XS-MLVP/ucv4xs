"""Register the native DUT and transaction-environment fixtures."""

from __future__ import annotations

import os

import pytest
from toffee import Agent, Execution, Scoreboard



@pytest.fixture(name='v_best_offset_prefetch_ut_check')
def ut_check_fixture():
    """Compare matrix evidence through a real Toffee Scoreboard per matrix ID.

    The managed runtime no longer provides the former plugin ``ut_check``
    fixture. Keep the exact matrix identities and comparisons in the project
    rather than dropping them or replacing them with truth-valued helpers.
    """
    scoreboards: dict[str, Scoreboard] = {}

    def check(matrix_id: str, *, expected, actual):
        if not isinstance(matrix_id, str) or not matrix_id:
            raise ValueError("ut_check matrix_id must be a non-empty string")
        scoreboard = scoreboards.get(matrix_id)
        if scoreboard is None:
            scoreboard = Scoreboard(matrix_id)
            scoreboards[matrix_id] = scoreboard
        return scoreboard.check(expected=expected, actual=actual)

    return check


@pytest.fixture(name='v_best_offset_prefetch_reference_model')
def reference_model_fixture():
    """Yield one isolated independent oracle and clear it on every exit path."""
    from suites.cache.l2.testbenches.v_best_offset_prefetch.model import IndependentPrefetchOracle
    model = IndependentPrefetchOracle()
    try:
        yield model
    finally:
        model.reset(epoch=0)


@pytest.fixture(name='v_best_offset_prefetch_native_dut')
def native_dut_fixture(request, toffee_register_dut):
    """Create, register, and always finish this test's real DUT instance."""
    from suites.cache.l2.dut.v_best_offset_prefetch import DUTVBestOffsetPrefetchDut
    seed = request.config.getoption("toffee_ut_seed", default=int(os.environ.get("UCV_SEED", "1")))
    dut = DUTVBestOffsetPrefetchDut(f"+verilator+seed+{seed}")
    try:
        toffee_register_dut(dut)
        request.node.user_properties.append(("toffee_ut_seed", seed))
        yield dut
    finally:
        dut.Finish()


@pytest.fixture(name='v_best_offset_prefetch_env')
async def v_best_offset_prefetch_env(v_best_offset_prefetch_native_dut, v_best_offset_prefetch_ut_check):
    """Expose one active Execution and the DUT transaction environment.

    Cleanup order is Execution components first, then the clock backend, then
    the native DUT fixture's ``Finish()``.
    """
    from suites.cache.l2.testbenches.v_best_offset_prefetch.env import VBestOffsetPrefetchDriver, VBestOffsetPrefetchEnv, VBestOffsetPrefetchMonitor, VBestOffsetPrefetchPorts
    v_best_offset_prefetch_native_dut.InitClock("clock")
    from ..env.backend import PrefetchClockBackend
    backend = PrefetchClockBackend(v_best_offset_prefetch_native_dut.GetXClock())
    try:
        ports = VBestOffsetPrefetchPorts(v_best_offset_prefetch_native_dut)
        driver = VBestOffsetPrefetchDriver(ports, v_best_offset_prefetch_native_dut.clock)
        monitor = VBestOffsetPrefetchMonitor(ports, v_best_offset_prefetch_native_dut.clock)
        environment = VBestOffsetPrefetchEnv(
            v_best_offset_prefetch_native_dut,
            v_best_offset_prefetch_ut_check,
            ports=ports,
            driver=driver,
            monitor=monitor,
        )
        interface = Agent("v_best_offset_prefetch", driver=driver, monitors={"prefetch": monitor})
        async with Execution(backend, agents=[interface]):
            yield environment
    finally:
        backend.close()
