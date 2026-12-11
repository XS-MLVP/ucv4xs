"""Register testbench-owned fixtures here; keep one suite pytest root."""
import pytest

pytest_plugins = (
    "ucv.pytest_selftest",
    "suites.soc.mbist.testbenches.l2_cache_pipeline.tests.fixtures",
    "suites.soc.mbist.testbenches.l2_slice0_pipeline.tests.fixtures",
    "suites.soc.mbist.testbenches.l2_slice2_pipeline.tests.fixtures",
    "suites.soc.mbist.testbenches.l2_slice3_pipeline.tests.fixtures",
)


@pytest.fixture
def dut_fixture():
    """Replace with the real owner fixture bound to the generated DUT."""
    pytest.fail("TODO: bind the generated DUT and register its owner fixture")
