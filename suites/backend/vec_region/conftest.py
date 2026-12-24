"""Register testbench-owned fixtures here; keep one suite pytest root."""
from __future__ import annotations

import pytest

pytest_plugins = (
    "ucv.pytest_selftest",
    "toffee._pytest_plugin",
    "suites.backend.vec_region.testbenches.iq_vialu.tests.fixtures",
    "suites.backend.vec_region.testbenches.iq_vialu_1.tests.fixtures",
    "suites.backend.vec_region.testbenches.iq_vialu_vidiv_vfmac_vfdiv.tests.fixtures",
    "suites.backend.vec_region.testbenches.iq_vialu_vimac_vmove_vfcvt_vfmac.tests.fixtures",
    "suites.backend.vec_region.testbenches.iq_vstd.tests.fixtures",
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
