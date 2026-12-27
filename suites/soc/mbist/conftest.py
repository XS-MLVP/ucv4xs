"""Register testbench-owned fixtures here; keep one suite pytest root."""
import pytest

pytest_plugins = (
    "suites.soc.mbist.testbenches.mbist_pipe_l2_prefetcher.tests.fixtures",
    "ucv.pytest_selftest",
)


@pytest.fixture
def dut_fixture():
    """Replace with the real owner fixture bound to the generated DUT."""
    pytest.fail("TODO: bind the generated DUT and register its owner fixture")
