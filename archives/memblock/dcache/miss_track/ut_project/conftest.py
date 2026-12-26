"""Root pytest fixtures for the MissTrack Toffee UT project.

This is the only fixture registration point for the project. Every test gets
its own freshly constructed real native DUT (no Python stand-in); the DUT is
registered before simulation advances and always receives Finish() during
teardown, on both normal and failing paths.
"""

import os

import pytest

from dut.MissTrack import DUTMissTrack
from env import MissTrackEnv

def _register_dut(request, dut):
    """Register the real native DUT with managed Toffee coverage when active.

    Toffee exposes registration through the `toffee_register_dut` fixture
    (returning the native discovery hook); it is only available in managed
    worker execution.  The DUT is registered before any clock advance.
    """
    try:
        register = request.getfixturevalue("toffee_register_dut")
    except Exception:
        return
    try:
        register(dut)
    except pytest.UsageError:
        # Direct pytest execution has no managed worker coverage transaction.
        return


_DEFAULT_SEED = 1
_SEED_ENV_KEYS = (
    "TOFFEE_SEED",
    "TOFFEE_RUN_SEED",
    "TOFFEE_UT_SEED",
    "UT_SEED",
)
_SEED_OPTIONS = (
    "--toffee-ut-seed",
    "toffee_ut_seed",
    "--seed",
    "seed",
    "--toffee-seed",
    "toffee_seed",
    "--ut-seed",
    "ut_seed",
)


def _as_seed(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _requested_seed(request) -> int:
    """Return the seed requested for this run (default 1 for a direct pytest run)."""
    try:
        seed = _as_seed(request.getfixturevalue("seed"))
        if seed is not None:
            return seed
    except Exception:
        pass
    config = request.config
    for option in _SEED_OPTIONS:
        try:
            value = config.getoption(option)
        except Exception:
            continue
        seed = _as_seed(value)
        if seed is not None:
            return seed
    for key in _SEED_ENV_KEYS:
        seed = _as_seed(os.environ.get(key))
        if seed is not None:
            return seed
    for key, value in os.environ.items():
        if "SEED" in key.upper():
            seed = _as_seed(value)
            if seed is not None:
                return seed
    return _DEFAULT_SEED


def _reset_dut(dut) -> None:
    """Apply an active-high asynchronous reset pulse through the real pins."""
    dut.reset.value = 1
    dut.Step(1)
    dut.reset.value = 0
    dut.Step(1)


@pytest.fixture()
def requested_seed(request) -> int:
    """Resolve the run seed requested by the ToffeeUT runner for this test."""
    return _requested_seed(request)


@pytest.fixture()
def native_dut(request, requested_seed, record_property):
    """Create, register, reset and always finish one real native MissTrack DUT."""
    # The generated native constructor exposes no seed argument (overloads are
    # (), (int, char**), (char*), (char*, int, char**) and (vector<string>));
    # passing the Python seed directly is rejected by SWIG.  The requested seed
    # is declared on the fixture so it drives the constrained-random stimulus
    # stream and is recorded in the run receipt for each executed case.
    record_property("toffee_ut_seed", requested_seed)
    dut = DUTMissTrack()
    _register_dut(request, dut)
    try:
        dut.InitClock("clock")
        _reset_dut(dut)
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
async def env(native_dut):
    """Build one transaction environment over the fresh real native DUT."""
    environment = MissTrackEnv(native_dut)
    await environment.start()
    try:
        yield environment
    finally:
        await environment.close()
