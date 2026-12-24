"""Register testbench-owned fixtures here; keep one suite pytest root."""
from __future__ import annotations

import pytest

pytest_plugins = (
    "ucv.pytest_selftest",
    "toffee._pytest_plugin",
    "suites.backend.fp_region.testbenches.dummy_dpic_wrapper.tests.fixtures",
    "suites.backend.fp_region.testbenches.flt_wb_data_path.tests.fixtures",
    "suites.backend.fp_region.testbenches.fp_reg_file.tests.fixtures",
    "suites.backend.fp_region.testbenches.fp_rf_read_arbiter.tests.fixtures",
    "suites.backend.fp_region.testbenches.iq_falu_fmul.tests.fixtures",
    "suites.backend.fp_region.testbenches.iq_falu_fmul_fcvt_fcmp.tests.fixtures",
    "suites.backend.fp_region.testbenches.iq_falu_fmul_fdiv.tests.fixtures",
    "suites.backend.fp_region.testbenches.iq_falu_fmul_fdiv_1.tests.fixtures",
    "suites.backend.fp_region.testbenches.pipe_falu_fmul.tests.fixtures",
    "suites.backend.fp_region.testbenches.pipe_falu_fmul_fcvt_fcmp.tests.fixtures",
    "suites.backend.fp_region.testbenches.pipe_falu_fmul_fdiv.tests.fixtures",
    "suites.backend.fp_region.testbenches.pipe_falu_fmul_fdiv_1.tests.fixtures",
)


@pytest.fixture
def dut_fixture():
    """Placeholder for unimplemented skeleton testbenches in this suite."""
    pytest.fail("TODO: bind the generated DUT and register its owner fixture")


def pytest_addoption(parser):
    try:
        parser.addoption(
            "--toffee-ut-seed",
            action="store",
            default=1,
            type=int,
            help="Deterministic seed for backend testbench random scenarios.",
        )
    except ValueError:
        pass
