"""Pytest ownership of the native DataStorage instance and transaction environment."""

from __future__ import annotations

import os

import pytest
import pytest_asyncio



@pytest.fixture(scope="function")
def data_storage_reference_model():
    """Start an independent input ledger for every case, without a native DUT."""
    from suites.cache.l2.testbenches.data_storage.model import DataStorageModel
    return DataStorageModel()


@pytest.fixture
def data_storage_native_dut(request, toffee_register_dut, record_property):
    """Provide each test with a registered, reset native instance."""
    from suites.cache.l2.dut.data_storage import DUTDataStorageDut
    from suites.cache.l2.testbenches.data_storage.env import DataStorageEnv, reset_to_idle
    seed = request.config.getoption("toffee_ut_seed", default=int(os.environ.get("UCV_SEED", "1")))
    argv = ["data_storage", f"+verilator+seed+{seed}"]
    dut = DUTDataStorageDut(argv)
    try:
        toffee_register_dut(dut)
        record_property("toffee_ut_seed", seed)
        record_property("native_constructor_argv", " ".join(argv))
        dut.InitClock("clock")
        reset_to_idle(dut)
        yield dut
    finally:
        dut.Finish()


_CALL_FAILED = pytest.StashKey[bool]()


@pytest.hookimpl(wrapper=True)
def pytest_runtest_makereport(item, call):
    report = yield
    if report.when == "call":
        item.stash[_CALL_FAILED] = report.failed
    return report


@pytest_asyncio.fixture
async def data_storage_env(data_storage_native_dut, request):
    """Run the interface environment under one Toffee Execution."""
    from suites.cache.l2.testbenches.data_storage.env import DataStorageEnv, reset_to_idle
    async with DataStorageEnv(data_storage_native_dut) as agent:
        yield agent
        # A failed comparison can leave the read live. Preserve the original
        # failure while the environment closes Execution and the backend.
        if not request.node.stash.get(_CALL_FAILED, False):
            agent.finish()
