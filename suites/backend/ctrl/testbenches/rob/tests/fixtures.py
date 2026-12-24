import os

import pytest

from suites.backend.ctrl.testbenches.shared.env.native import lazy_dut_class as _ucv_load_dut_class
DUTRob = _ucv_load_dut_class('rob')

try:
    from toffee_test import toffee_register_dut
except ImportError:
    try:
        from toffee import toffee_register_dut
    except ImportError:
        def toffee_register_dut(dut):
            return dut

DEFAULT_SEED = 20261203


def _configured_seed(request):
    for option in ("--seed", "--toffee-seed", "--ut-seed"):
        try:
            value = request.config.getoption(option)
        except Exception:
            continue
        if value is not None:
            return int(value)

    for name in ("TOFFEE_SEED", "TOFFEE_TEST_SEED", "TOFFEEUT_SEED", "UT_SEED"):
        value = os.environ.get(name)
        if value:
            return int(value)

    return DEFAULT_SEED


@pytest.fixture
def rob__seed(request):
    """Requested seed declared by the native fixture and random tests."""
    return _configured_seed(request)


@pytest.fixture
def rob__native_seed(rob__seed):
    """Explicit declared native seed consumed by the random tests."""
    seed = rob__seed
    return seed


@pytest.fixture
def rob__random_seed(rob__seed):
    """Alias so random tests can derive reproducible streams from the seed."""
    seed = rob__seed
    return seed


@pytest.fixture
def rob__native_dut(request, rob__seed):
    # Declare the seed the native constructor actually receives so the runner
    # records declared_native_seed instead of leaving it null.
    seed = rob__seed
    request.node.user_properties.append(("toffee_ut_seed", seed))
    native_args = [f"+seed={seed}"]
    dut = DUTRob(native_args)
    dut._rob_seed = seed
    dut._rob_native_args = native_args
    toffee_register_dut(dut)
    try:
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
def rob__dut(rob__native_dut):
    native_dut = rob__native_dut
    return native_dut


@pytest.fixture
async def rob__env(rob__native_dut):
    native_dut = rob__native_dut
    from suites.backend.ctrl.testbenches.rob.env import RobEnv

    async with RobEnv(native_dut) as environment:
        yield environment
