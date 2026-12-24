"""Root pytest fixtures for the IssueQueueVialu_1 native DUT."""

import os

import pytest

from suites.backend.vec_region.testbenches.shared.env.native import lazy_dut_class as _ucv_load_dut_class
DUTIssueQueueVialu_1 = _ucv_load_dut_class('iq_vialu_1')
from suites.backend.vec_region.testbenches.shared.env.native import lazy_xspcomm as _ucv_load_xspcomm
xsp = _ucv_load_xspcomm('iq_vialu_1')
from suites.backend.vec_region.testbenches.iq_vialu_1.env import IssueQueueVialuEnv


_DEFAULT_SEED = 1


def _requested_seed(config):
    """Return the seed handed down by the Toffee runner."""
    for option in ("toffee_ut_seed", "--seed", "seed", "--toffee-seed"):
        try:
            value = config.getoption(option, default=None)
        except (ValueError, KeyError):
            continue
        if value is not None:
            return int(value)

    for name in ("TOFFEE_SEED", "PYTEST_RANDOM_SEED", "TOFFEE_UT_SEED"):
        value = os.environ.get(name)
        if value:
            return int(value)

    return _DEFAULT_SEED


@pytest.fixture
def iq_vialu_1__ut_seed(request):
    """Expose the runner-requested seed so random cases share one source."""
    return _requested_seed(request.config)


@pytest.fixture
def iq_vialu_1__native_dut(request, toffee_register_dut, iq_vialu_1__ut_seed):
    """Create, register, reset, and finish one real native DUT per test."""
    ut_seed = iq_vialu_1__ut_seed
    xsp.XSeed(ut_seed)
    request.node.user_properties.append(("toffee_ut_seed", ut_seed))
    dut = DUTIssueQueueVialu_1()
    toffee_register_dut(dut)
    dut.InitClock("clock")

    try:
        dut.reset.value = 1
        dut.Step(2)
        dut.reset.value = 0
        dut.Step(1)
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
def iq_vialu_1__env(iq_vialu_1__native_dut):
    """Expose the declared environment over the single per-test DUT."""
    native_dut = iq_vialu_1__native_dut
    return IssueQueueVialuEnv(native_dut)
