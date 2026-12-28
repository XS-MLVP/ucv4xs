"""Register testbench-owned fixtures here; keep one suite pytest root."""
pytest_plugins = (
    "ucv.pytest_selftest",
    "suites.soc.clock_reset.testbenches.reset_gen.tests.fixtures",
)
