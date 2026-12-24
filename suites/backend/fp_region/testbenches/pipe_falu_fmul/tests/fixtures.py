import os
import sys

import pytest

_ROOT = os.path.dirname(os.path.abspath(__file__))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from suites.backend.fp_region.testbenches.shared.env.native import lazy_dut_class as _ucv_load_dut_class
DUTIssuePipeFaluFmul = _ucv_load_dut_class('pipe_falu_fmul')
from suites.backend.fp_region.testbenches.pipe_falu_fmul.env import IssuePipeFaluFmulEnv
from toffee._pytest_plugin import toffee_register_dut


DUT_CLASS = DUTIssuePipeFaluFmul


def pytest_collection_modifyitems(config, items):
    """Pause managed functional sampling for selftest items.

    Selftests exercise the same per-edge sampling path but are explicitly not
    DUT functional credit; marking them here keeps their bins out of the formal
    functional coverage report while native collection still runs.
    """
    for item in items:
        if item.get_closest_marker("selftest") is not None:
            item.add_marker(pytest.mark.toffee_functional_coverage(False))


def _requested_seed(config):
    option = getattr(config.option, "toffee_ut_seed", None)
    if option is not None:
        return int(option)
    for name in ("--toffee-ut-seed", "--seed", "seed"):
        try:
            value = config.getoption(name, default=None)
        except (KeyError, ValueError):
            continue
        if value is not None:
            return int(value)
    return 1


@pytest.fixture
def pipe_falu_fmul__native_dut(request, toffee_register_dut):
    seed = _requested_seed(request.config)
    dut = DUT_CLASS(["+verilator+seed+%d" % seed])
    toffee_register_dut(dut)
    request.node.user_properties.append(("toffee_ut_seed", seed))
    yield dut


@pytest.fixture
def pipe_falu_fmul__ut_seed(request):
    """The requested native seed, so a test's Python RNG is reproducible.

    ``native_dut`` passes the same value to the native constructor, so a
    constrained-random case keyed off this fixture stays aligned with the
    recorded run seed for targeted/full reconciliation.
    """
    return _requested_seed(request.config)


@pytest.fixture
def pipe_falu_fmul__env(pipe_falu_fmul__native_dut):
    native_dut = pipe_falu_fmul__native_dut
    try:
        environment = IssuePipeFaluFmulEnv(native_dut)
        environment.reset()
    except Exception:
        native_dut.Finish()
        raise
    try:
        yield environment
    finally:
        environment.finish()


@pytest.fixture
def pipe_falu_fmul__dut(pipe_falu_fmul__env):
    env = pipe_falu_fmul__env
    return env.dut
