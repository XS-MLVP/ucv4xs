"""Register testbench-owned fixtures here; keep one suite pytest root."""
import pytest

pytest_plugins = (
    "suites.cache.l2.testbenches.grant_buffer.tests.fixtures",
    "suites.cache.l2.testbenches.rxdat.tests.fixtures",
    "ucv.pytest_selftest",
)


@pytest.fixture
def dut_fixture():
    """Replace with the real owner fixture bound to the generated DUT."""
    pytest.fail("TODO: bind the generated DUT and register its owner fixture")
