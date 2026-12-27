"""Register the native environment and offline model fixtures at the pytest root."""

from __future__ import annotations

import os

import pytest
import pytest_asyncio



@pytest.fixture
def prefetch_controller_model_check():
    """Open a fresh offline obligation ledger and checker for each replay."""

    from suites.cache.l2.testbenches.prefetch_controller.checker import PrefetchChecker
    from suites.cache.l2.testbenches.prefetch_controller.model import plan_obligations
    def open_replay(events):
        obligations = plan_obligations(events)
        return obligations, PrefetchChecker(obligations)

    return open_replay


@pytest.fixture
def prefetch_controller_native_dut(toffee_register_dut, request):
    """Own one private simulator; the environment owns all pin and clock activity."""

    from suites.cache.l2.dut.prefetch_controller import DUTPrefetchControllerDut
    seed = int(request.config.getoption("toffee_ut_seed", default=int(os.environ.get("UCV_SEED", "1"))))
    dut = DUTPrefetchControllerDut(["prefetch_controller", f"+verilator+seed+{seed}"])
    try:
        toffee_register_dut(dut)
        request.node.user_properties.append(("toffee_ut_seed", seed))
        yield dut
    finally:
        dut.Finish()


@pytest_asyncio.fixture
async def prefetch_controller_env(prefetch_controller_native_dut, request):
    """Bind the per-test native DUT to the semantic transaction environment."""

    from suites.cache.l2.testbenches.prefetch_controller.env import open_prefetch_env
    capture = request.node.get_closest_marker("selftest") is None
    async with open_prefetch_env(prefetch_controller_native_dut, capture=capture) as environment:
        yield environment
