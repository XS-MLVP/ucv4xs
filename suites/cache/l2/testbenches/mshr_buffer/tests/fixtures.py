"""Register the per-test native MSHRBuffer fixture."""

from __future__ import annotations

import os

import pytest



@pytest.fixture
def mshr_buffer_native_seed(pytestconfig):
    """Share the runner seed between the native constructor and stimulus."""
    requested = pytestconfig.getoption("toffee_ut_seed", default=int(os.environ.get("UCV_SEED", "1")))
    explicit = os.environ.get("TOFFEE_UT_SEED")
    if requested is not None and explicit is not None and int(requested) != int(explicit):
        raise ValueError("Conflicting pytest and TOFFEE_UT_SEED values")
    print(f"pytest toffee_ut_seed={requested!r}")
    return int(requested if requested is not None else explicit or "1")


@pytest.fixture
def mshr_buffer_native_dut(toffee_register_dut, mshr_buffer_native_seed, record_property):
    """Construct, register and initialize a fresh native DUT for each test."""
    from suites.cache.l2.dut.mshr_buffer import DUTMshrBufferDut
    from suites.cache.l2.testbenches.mshr_buffer.env import reset_to_idle
    argv = ["mshr_buffer", f"+verilator+seed+{mshr_buffer_native_seed}"]
    dut = DUTMshrBufferDut(argv)
    try:
        toffee_register_dut(dut)
        # Report the same seed passed to the constructor after registration.
        record_property("toffee_ut_seed", mshr_buffer_native_seed)
        print(f"TOFFEE_UT_SEED={os.environ.get('TOFFEE_UT_SEED')!r} native argv={argv!r}")
        reset_to_idle(dut)
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
def mshr_buffer_env(mshr_buffer_native_dut):
    """Create the agent after native startup. Scenarios own its Execution context."""
    from suites.cache.l2.testbenches.mshr_buffer.env.agent import MSHRBufferAgent

    return MSHRBufferAgent(mshr_buffer_native_dut)


@pytest.fixture(scope="function")
def mshr_buffer_reference_model():
    """Give each case a fresh history model with no native DUT lifecycle."""
    from suites.cache.l2.testbenches.mshr_buffer.model import MSHRBufferModel

    # The model owns only in-memory state. Pytest releases it with the case.
    return MSHRBufferModel()
