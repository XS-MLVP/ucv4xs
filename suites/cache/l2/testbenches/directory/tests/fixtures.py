"""Root fixtures for Directory's native environment and independent model."""

from __future__ import annotations

import os

import pytest



def pytest_configure(config):
    config.addinivalue_line("markers", "modelcheck: independent Directory model self-check")


@pytest.fixture
def directory_model():
    """Provide fresh model history for each test without a native DUT."""
    from suites.cache.l2.testbenches.directory.model import DirectoryModel
    return DirectoryModel()


@pytest.fixture
def directory_toffee_run_seed(request):
    """Share the runner's requested seed between native and Python sampling."""
    seed = request.config.getoption("toffee_ut_seed", default=int(os.environ.get("UCV_SEED", "1")))
    return 1 if seed is None else seed


@pytest.fixture
def directory_native_dut(request, directory_toffee_run_seed, toffee_register_dut):
    """Construct and register one seeded native DUT before any clock advances."""
    from suites.cache.l2.dut.directory import DUTDirectoryDut, StringVector
    argv = ["directory", f"+verilator+seed+{directory_toffee_run_seed}"]
    native_args = StringVector(argv)
    dut = DUTDirectoryDut(native_args)
    try:
        toffee_register_dut(dut)
        request.node.user_properties.append(("toffee_ut_seed", directory_toffee_run_seed))
        print(f"Directory native constructor argv: {argv!r}")
        yield dut
    except BaseException as error:
        try:
            dut.Finish()
        except BaseException as cleanup_error:
            error.add_note(f"Native DUT Finish also failed: {cleanup_error!r}")
        raise
    else:
        dut.Finish()


@pytest.fixture
def directory_idle_native_dut(directory_native_dut):
    """Provide a reset, idle DUT to legacy native-only callers."""
    from suites.cache.l2.testbenches.directory.env import Environment, reset_and_idle
    reset_and_idle(directory_native_dut)
    return directory_native_dut


@pytest.fixture
async def directory_env(request, directory_native_dut):
    from suites.cache.l2.testbenches.directory.env import Environment, reset_and_idle
    capture = request.node.get_closest_marker("selftest") is None
    async with Environment(directory_native_dut, capture=capture) as agent:
        yield agent
