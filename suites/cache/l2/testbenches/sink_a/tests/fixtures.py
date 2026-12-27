"""Pytest fixtures for the current SinkA native DUT build."""

from __future__ import annotations

import os

import pytest
import pytest_asyncio
from toffee import MemoryBackend



def _requested_seed(request):
    raw_seed = request.config.getoption("toffee_ut_seed", default=int(os.environ.get("UCV_SEED", "1")))
    if raw_seed is None:
        return 1
    if isinstance(raw_seed, bool):
        raise TypeError("toffee_ut_seed must be an integer, not bool")
    try:
        seed = int(raw_seed)
    except (TypeError, ValueError) as error:
        raise ValueError(f"invalid toffee_ut_seed: {raw_seed!r}") from error
    if seed < 0:
        raise ValueError(f"toffee_ut_seed must be non-negative: {seed}")
    return seed


@pytest.fixture(scope="function")
def sink_a_a_beat_model():
    """Give each independent model selftest a fresh ledger with no runtime resources."""
    from suites.cache.l2.testbenches.sink_a.model import ABeatAcceptanceModel
    return ABeatAcceptanceModel()


@pytest.fixture(scope="function")
def sink_a_native_dut(request, toffee_register_dut):
    """Create, register, initialize, and always finish one real SinkA DUT."""
    from suites.cache.l2.dut.sink_a import DUTSinkADut
    from suites.cache.l2.testbenches.sink_a.env.bundle import INPUT_PORTS, SinkABundle
    seed = _requested_seed(request)
    dut = DUTSinkADut(["sink_a", f"+verilator+seed+{seed}"])
    try:
        # `toffee_ut_native_seed` is the local cross-check and `toffee_ut_seed`
        # is the key the case reporter records as declared_native_seed.
        request.node.user_properties.append(("toffee_ut_native_seed", seed))
        request.node.user_properties.append(("toffee_ut_seed", seed))
        toffee_register_dut(dut)
        bundle = SinkABundle.bind(dut)
        with bundle.claim_inputs("native_dut initialization") as write:
            write(dict.fromkeys(INPUT_PORTS, 0))
            dut.RefreshComb()
        yield dut
    finally:
        dut.Finish()


@pytest_asyncio.fixture
async def sink_a_env(sink_a_native_dut, request):
    """Own one checked agent/Execution over this test's combinational DUT."""
    # This leaf has no clock. Toffee owns each evaluation through on_comb;
    # the callback evaluates the actual Verilated DUT and its XData bindings.
    from suites.cache.l2.testbenches.sink_a.env import SinkAEnvironment
    from suites.cache.l2.testbenches.sink_a.env.bundle import INPUT_PORTS, SinkABundle
    backend = MemoryBackend(on_comb=sink_a_native_dut.RefreshComb)
    try:
        bundle = SinkABundle.bind(sink_a_native_dut)
        environment = SinkAEnvironment(
            bundle,
            backend,
            capture_coverage=request.node.get_closest_marker("selftest") is None,
        )
        async with environment.execution:
            yield environment
    finally:
        backend.close()
