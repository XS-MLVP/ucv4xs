"""Root pytest fixture registration for the IssuePipeFaluFmulFdiv unit tests.

This is the single fixture registration point for the whole project. The
native DUT fixture below creates and resets one real compiled DUT per test,
registers it with Toffee's managed native collector *before* advancing the
clock, and always calls ``Finish()`` on teardown (normal or exception path).

Clock / sampling contract (from ``docs/spec/design/IssuePipeFaluFmulFdiv.md``):
    * single ``clock`` pin, every register samples on the rising edge;
    * ``reset`` is asynchronous, active-high (``posedge reset``).

The DUT has no ready/valid handshake; inputs are latched on the rising edge, so
no acceptance obligation is invented here.
"""

import pytest

from suites.backend.fp_region.testbenches.shared.env.native import lazy_dut_class as _ucv_load_dut_class
DUTIssuePipeFaluFmulFdiv = _ucv_load_dut_class('pipe_falu_fmul_fdiv')
from suites.backend.fp_region.testbenches.pipe_falu_fmul_fdiv.env import IssuePipeEnv

DUT_CLOCK_PIN = "clock"
DUT_RESET_PIN = "reset"
DUT_EXPORT = "IssuePipeFaluFmulFdiv"

RESET_ASSERT_CYCLES = 2
RESET_RELEASE_CYCLES = 1


def _requested_seed(config):
    """Return the seed requested by the runner (``--toffee-ut-seed``)."""

    seed = getattr(config.option, "toffee_ut_seed", None)
    return 1 if seed is None else int(seed)


def _native_constructor_args(seed):
    """Build argv-style native constructor arguments carrying the seed.

    The compiled ``DutUnifiedBase`` exposes only argv-style overloads (no plain
    ``int`` seed), so the requested seed is forwarded through Verilator's
    standard seed plusarg.
    """

    return [DUT_EXPORT, f"+verilator+seed+{seed}"]


@pytest.fixture()
def pipe_falu_fmul_fdiv__native_dut(request, toffee_register_dut):
    """Create, register, reset, and finish one real DUT for a single test."""

    seed = _requested_seed(request.config)
    instance = DUTIssuePipeFaluFmulFdiv(_native_constructor_args(seed))
    instance.InitClock(DUT_CLOCK_PIN)
    # Declare the seed actually handed to the native constructor so the run
    # receipt shows the real wiring, not just the requested value.
    request.node.user_properties.append(("toffee_ut_seed", seed))
    try:
        # Register before advancing simulation so native coverage and waveform
        # capture observe this exact instance.
        toffee_register_dut(instance)
        instance.reset.value = 1
        instance.Step(RESET_ASSERT_CYCLES)
        instance.reset.value = 0
        instance.Step(RESET_RELEASE_CYCLES)
        yield instance
    finally:
        instance.Finish()


@pytest.fixture()
async def pipe_falu_fmul_fdiv__env(pipe_falu_fmul_fdiv__native_dut):
    """One transaction environment bound to this test's real native DUT.

    Finalization order is env/Execution -> backend -> native DUT: this async
    fixture is torn down before ``native_dut`` (its dependency), and the env
    closes its Execution and backend without touching the DUT's ``Finish``.
    """

    native_dut = pipe_falu_fmul_fdiv__native_dut
    instance = IssuePipeEnv(native_dut)
    await instance.__aenter__()
    try:
        yield instance
    finally:
        await instance.__aexit__(None, None, None)
