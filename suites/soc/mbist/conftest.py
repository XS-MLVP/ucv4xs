"""Register testbench-owned fixtures here; keep one suite pytest root."""
pytest_plugins = (
    "ucv.pytest_selftest",
    "suites.soc.mbist.testbenches.mbist_intf_frontend.tests.fixtures",
    "suites.soc.mbist.testbenches.mbist_pipe_frontend.tests.fixtures",
)
