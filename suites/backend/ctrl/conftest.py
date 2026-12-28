"""Register testbench-owned fixtures here; keep one suite pytest root."""
from __future__ import annotations

import pytest

pytest_plugins = (
    "ucv.pytest_selftest",
    "toffee._pytest_plugin",
    "suites.backend.ctrl.testbenches.decode_stage.tests.fixtures",
    "suites.backend.ctrl.testbenches.dispatch.tests.fixtures",
    "suites.backend.ctrl.testbenches.fusion_decoder.tests.fixtures",
    "suites.backend.ctrl.testbenches.gpa_mem.tests.fixtures",
    "suites.backend.ctrl.testbenches.h_perf_counter.tests.fixtures",
    "suites.backend.ctrl.testbenches.lsq_enq_ctrl.tests.fixtures",
    "suites.backend.ctrl.testbenches.mem_ctrl.tests.fixtures",
    "suites.backend.ctrl.testbenches.perf_events_module.tests.fixtures",
    "suites.backend.ctrl.testbenches.pipe_group_connect.tests.fixtures",
    "suites.backend.ctrl.testbenches.pipeline_connect_pipe.tests.fixtures",
    "suites.backend.ctrl.testbenches.redirect_generator.tests.fixtures",
    "suites.backend.ctrl.testbenches.rename.tests.fixtures",
    "suites.backend.ctrl.testbenches.rob.tests.fixtures",
    "suites.backend.ctrl.testbenches.sync_data_module_template_backend_pc_64_entry.tests.fixtures",
    "suites.backend.ctrl.testbenches.top_down_gen.tests.fixtures",
    "suites.backend.ctrl.testbenches.trace.tests.fixtures",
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
def ut_check():
    """Compare one planned matrix cell using Toffee Scoreboard."""
    from toffee.scoreboard import Scoreboard

    def compare(cell, *, expected, actual):
        if not isinstance(cell, str) or not cell.strip():
            raise ValueError("Call ut_check with a non-empty behavior_matrix id")
        Scoreboard(cell).check(expected=expected, actual=actual)

    return compare
