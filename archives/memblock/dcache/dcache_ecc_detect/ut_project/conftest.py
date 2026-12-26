"""Root pytest fixtures for the DCacheEccDetect native DUT.

The project uses the compiled native Toffee package in dut/DCacheEccDetect.
Each test gets a fresh DUT instance; the DUT is combinational and has no
reset or clock port. The requested native seed is forwarded through the
generated picker constructor arguments so the simulator, not just the
receipt metadata, receives it.
"""

import os

import pytest

try:
    from toffee import toffee_register_dut
except ImportError:
    # Installed Toffee build does not expose the optional registration hook.
    # Keep the real native DUT fixture usable; no Python DUT substitute is
    # created when the hook is absent.
    def toffee_register_dut(dut):
        return dut

from dut.DCacheEccDetect import DUTDCacheEccDetect

from env.agent import DCacheEccDetectEnv


_SEED_ENV_NAMES = (
    "TOFFEE_SEED",
    "TOFFEE_UT_SEED",
    "UCAGENT_SEED",
    "UCA_SEED",
)


def _requested_seed(request) -> int:
    """Read the seed requested by RunToffee or the direct pytest runner."""
    config = getattr(request, "config", None)
    if config is not None:
        for option in ("--toffee-ut-seed", "--toffee-seed", "--seed"):
            try:
                value = config.getoption(option)
            except (ValueError, AttributeError):
                continue
            if value is not None:
                return int(value)
    for name in _SEED_ENV_NAMES:
        value = os.environ.get(name)
        if value not in (None, ""):
            return int(value)
    return 1


@pytest.fixture
def native_dut(request):
    """Create, register, yield, and always finish one real native DUT."""
    seed = _requested_seed(request)
    # Declare the actual seed forwarded to the native constructor so the
    # runner receipt records it (toffee_ut_seed user property).
    request.node.user_properties.append(("toffee_ut_seed", seed))
    dut = DUTDCacheEccDetect([f"+verilator+seed+{seed}"])
    try:
        toffee_register_dut(dut)
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
def requested_seed(request) -> int:
    """Expose the same requested seed that is forwarded to the native DUT."""
    return _requested_seed(request)


@pytest.fixture
def env(native_dut):
    """Build the real-DUT transaction environment and release it cleanly.

    Fixture teardown order is the reverse of setup: the env fixture is
    finalized (components -> Bundle claims) before native_dut calls Finish(),
    so the native DUT is always released after all environment components.
    """
    environment = DCacheEccDetectEnv(native_dut)
    try:
        yield environment
    finally:
        environment.close()
