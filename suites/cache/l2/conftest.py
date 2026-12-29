"""Register testbench-owned fixtures here; keep one suite pytest root."""
import pytest

pytest_plugins = (
    "suites.cache.l2.testbenches.txrsp.tests.fixtures",
    "suites.cache.l2.testbenches.directory.tests.fixtures",
    "suites.cache.l2.testbenches.mshr_ctl.tests.fixtures",
    "suites.cache.l2.testbenches.request_buffer.tests.fixtures",
    "suites.cache.l2.testbenches.slice0.tests.fixtures",
    "suites.cache.l2.testbenches.slice1.tests.fixtures",
    "suites.cache.l2.testbenches.slice2.tests.fixtures",
    "suites.cache.l2.testbenches.slice3.tests.fixtures",
    "suites.cache.l2.testbenches.spec_miss_a_buffer.tests.fixtures",
    "ucv.pytest_selftest",
)


@pytest.fixture
def dut_fixture():
    """Replace with the real owner fixture bound to the generated DUT."""
    pytest.fail("TODO: bind the generated DUT and register its owner fixture")


@pytest.fixture
def toffee_ut_sim_args():
    """Return Picker simulator arguments without requiring UCAgent RunToffee."""
    def _arguments(_dut_class, *args):
        return tuple(str(a) for a in args)
    return _arguments


@pytest.fixture
def ut_check():
    """Compare one planned matrix cell using Toffee Scoreboard."""
    from toffee.scoreboard import Scoreboard

    def compare(cell, *, expected, actual):
        if not isinstance(cell, str) or not cell.strip():
            raise ValueError("Call ut_check with a non-empty behavior_matrix id")
        Scoreboard(cell).check(expected=expected, actual=actual)

    return compare
