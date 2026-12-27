"""Project-root fixture registration for the real reri_error_adapter DUT."""

from __future__ import annotations

import os

from typing import Any

import pytest
import pytest_asyncio



def _requested_seed(request: pytest.FixtureRequest) -> int:
    value = request.config.getoption("toffee_ut_seed", default=int(os.environ.get("UCV_SEED", "1")))
    if value is None:
        return 1
    try:
        return int(value)
    except (TypeError, ValueError) as exc:
        raise pytest.UsageError(
            f"--toffee-ut-seed must be an integer, got {value!r}"
        ) from exc


@pytest.fixture
def reri_error_adapter_native_dut(request: pytest.FixtureRequest, toffee_register_dut: Any):
    """Create, register, and deterministically finish one real native DUT."""

    from suites.cache.l2.dut.reri_error_adapter import DUTTLRERIErrorAdapterDut
    seed = _requested_seed(request)
    dut = DUTTLRERIErrorAdapterDut([f"+verilator+seed+{seed}"])
    dut._toffee_requested_seed = seed
    request.node.user_properties.append(("toffee_ut_seed", seed))
    try:
        toffee_register_dut(dut)
        yield dut
    finally:
        dut.Finish()


@pytest_asyncio.fixture
async def reri_error_adapter_env(reri_error_adapter_native_dut: Any):
    """Enter the single Execution and tear it down before native DUT release."""

    from suites.cache.l2.testbenches.reri_error_adapter.env import ReriErrorAdapterEnv
    environment = ReriErrorAdapterEnv(reri_error_adapter_native_dut)
    await environment.start()
    try:
        yield environment
    finally:
        await environment.finish()


@pytest.fixture
def reri_error_adapter_reference_model() -> ReriErrorAdapterReferenceModel:
    """Return a fresh independent oracle without depending on the live DUT."""

    from suites.cache.l2.testbenches.reri_error_adapter.model import ReriErrorAdapterReferenceModel
    return ReriErrorAdapterReferenceModel()


@pytest.fixture
def reri_error_adapter_model_checker(
    reri_error_adapter_reference_model: ReriErrorAdapterReferenceModel,
) -> ReriErrorAdapterModelChecker:
    """Bind one isolated checker to the same fresh independent model."""

    from suites.cache.l2.testbenches.reri_error_adapter.checker import ReriErrorAdapterModelChecker
    from suites.cache.l2.testbenches.reri_error_adapter.model import ReriErrorAdapterReferenceModel
    return ReriErrorAdapterModelChecker(reri_error_adapter_reference_model)
