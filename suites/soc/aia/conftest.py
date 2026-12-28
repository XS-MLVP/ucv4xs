"""Register testbench-owned fixtures here; keep one suite pytest root."""
pytest_plugins = (
    "ucv.pytest_selftest",
    "suites.soc.aia.testbenches.imsic.tests.fixtures",
    "suites.soc.aia.testbenches.imsic_wrap.tests.fixtures",
)
