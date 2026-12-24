"""Root pytest fixtures for the Trace native DUT.

The DUT is the compiled picker/verilator package under ``dut/Trace`` built from
``Trace_RTL/Trace.sv`` (top ``Trace``) plus ``Trace_RTL/TraceBuffer.sv``; it is
a real native package, not a Python stand-in.  This module is the single
fixture registration point: no DUT subdirectory owns a second conftest.py or
pytest.ini.

Release order is components/Execution -> Backend -> DUT.  The environment
fixture owns one Execution and one XCommClockBackend over the same native DUT;
the native DUT is released last by ``native_dut``.
"""

import pytest
import pytest_asyncio

from suites.backend.ctrl.testbenches.shared.env.native import lazy_dut_class as _ucv_load_dut_class
DUTTrace = _ucv_load_dut_class('trace')
from suites.backend.ctrl.testbenches.trace.env import TraceEnv
from suites.backend.ctrl.testbenches.trace.env.bundle import build_trace_bundles


def _requested_seed(request):
    """Return the seed requested for this run through the ToffeeUT option."""
    return int(request.config.getoption("--toffee-ut-seed"))


@pytest.fixture
def trace__native_dut(request, toffee_register_dut):
    """Create, register, reset and hand over the real Trace native DUT."""
    seed = _requested_seed(request)
    request.node.user_properties.append(("toffee_ut_seed", seed))

    # Pass the requested seed into the native constructor argument vector and
    # record the exact argv so scenario tests can check the fixture wiring.
    ctor_argv = f"+verilator+seed+{seed}"
    request.node.user_properties.append(("toffee_ut_native_ctor_argv", ctor_argv))
    dut = DUTTrace([ctor_argv])
    toffee_register_dut(dut)
    dut.InitClock("clock")

    dut.reset.value = 1
    dut.Step(2)
    dut.reset.value = 0
    dut.Step(1)

    # Reject a missing/extra/direction/width-wrong real pin surface before any
    # scenario runs.  This validates the exported pins, not the DUT behaviour.
    build_trace_bundles(dut)

    try:
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
def trace__dut(trace__native_dut):
    """Alias for scenario tests; the same single native instance."""
    native_dut = trace__native_dut
    return native_dut


@pytest.fixture
def trace__trace_bundles(trace__native_dut):
    """Bound input/output transaction views for the same native instance."""
    native_dut = trace__native_dut
    return build_trace_bundles(native_dut)


@pytest_asyncio.fixture
async def trace__env(trace__native_dut):
    """Transaction environment over the same real native instance."""
    native_dut = trace__native_dut
    environment = TraceEnv(native_dut)
    async with environment:
        yield environment
