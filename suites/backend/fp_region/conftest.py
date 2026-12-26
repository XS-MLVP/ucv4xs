"""Register testbench-owned fixtures here; keep one suite pytest root."""
from __future__ import annotations

import pytest

pytest_plugins = (
    "ucv.pytest_selftest",
    "toffee._pytest_plugin",
    "suites.backend.fp_region.testbenches.region.tests.fixtures",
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
