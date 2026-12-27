"""Register testbench-owned fixtures here; keep one suite pytest root."""
from __future__ import annotations

import pytest

pytest_plugins = (
    "ucv.pytest_selftest",
    "toffee._pytest_plugin",
    "suites.backend.vec_region.testbenches.exception_merge.tests.fixtures",
    "suites.backend.vec_region.testbenches.get_e8_offset_in_vreg.tests.fixtures",
    "suites.backend.vec_region.testbenches.region.tests.fixtures",
    "suites.backend.vec_region.testbenches.pipe_vialu_vimac_vmove_vfcvt_vfmac.tests.fixtures",
    "suites.backend.vec_region.testbenches.iq_vialu.tests.fixtures",
    "suites.backend.vec_region.testbenches.iq_vialu_1.tests.fixtures",
    "suites.backend.vec_region.testbenches.iq_vialu_vidiv_vfmac_vfdiv.tests.fixtures",
    "suites.backend.vec_region.testbenches.iq_vialu_vimac_vmove_vfcvt_vfmac.tests.fixtures",
    "suites.backend.vec_region.testbenches.iq_vstd.tests.fixtures",
    "suites.backend.vec_region.testbenches.nf_mapped_elem_idx.tests.fixtures",
    "suites.backend.vec_region.testbenches.pipe_vialu.tests.fixtures",
    "suites.backend.vec_region.testbenches.pipe_vialu_1.tests.fixtures",
    "suites.backend.vec_region.testbenches.pipe_vialu_vidiv_vfmac_vfdiv.tests.fixtures",
    "suites.backend.vec_region.testbenches.pipe_vstd.tests.fixtures",
    "suites.backend.vec_region.testbenches.pipe_vstd_1.tests.fixtures",
    "suites.backend.vec_region.testbenches.vf_reg_file.tests.fixtures",
    "suites.backend.vec_region.testbenches.vl_reg_file.tests.fixtures",
    "suites.backend.vec_region.testbenches.wb_data_path.tests.fixtures",
    "suites.backend.vec_region.testbenches.wb_fu_busy_table.tests.fixtures",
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
