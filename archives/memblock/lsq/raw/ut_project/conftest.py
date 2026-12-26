"""Root pytest fixtures for the real LoadQueueRAW native DUT.

This module is the single fixture-registration entry for the project.  Every
test gets a fresh native Verilator DUT created from the compiled package under
`dut/LoadQueueRAW`, registered with Toffee before any simulation advance, and
finished on both normal and exceptional teardown paths.

The `env` fixture wraps the same real DUT in `LoadQueueRAWEnv`, whose single
`Execution` owns all timing advancement, drivers, monitor, checker and
coverage registration.
"""

import pytest

from dut.LoadQueueRAW import DUTLoadQueueRAW


def _native_ctor_args(seed: int):
    """Pass the requested seed into the Verilator native constructor."""
    return [f"+verilator+seed+{int(seed)}"]


@pytest.fixture
def native_seed(request):
    """Requested seed shared by Python scenario generation and native_dut."""
    return int(request.config.getoption("toffee_ut_seed"))


@pytest.fixture
def native_dut(request, toffee_register_dut, native_seed):
    """Create, register, reset and tear down one real LoadQueueRAW DUT."""
    seed = native_seed
    # Declare the seed that this fixture uses so the run receipt records it;
    # the native constructor argv below is the actual mechanism.
    user_properties = getattr(request.node, "user_properties", None)
    if user_properties is not None:
        user_properties.append(("toffee_ut_seed", seed))

    dut = DUTLoadQueueRAW(_native_ctor_args(seed))
    # Register before any simulation advance so the runner can bind the
    # native instance to the current build and waveform evidence.
    toffee_register_dut(dut)
    try:
        # Register the exported clock pin with XClock before stepping so
        # XCommClockBackend and the initial reset use real clock edges.
        dut.InitClock("clock")
        # Initial reset: hold the asynchronous active-high reset for 6 rising
        # edges, then release it and observe a 4-cycle warmup with all inputs
        # idle.  The exact reset contract is an open spec item; this fixture
        # sequence only establishes a clean starting state for each test.
        dut.reset.value = 1
        dut.Step(6)
        dut.reset.value = 0
        dut.Step(4)
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
async def env(native_dut):
    """Wrap the real native DUT in the single-Execution transaction env."""
    from env import LoadQueueRAWEnv

    async with LoadQueueRAWEnv(native_dut) as environment:
        yield environment
