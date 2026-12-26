import sys
from pathlib import Path

import pytest
from toffee import XCommClockBackend

_PROJECT_DIR = Path(__file__).resolve().parent
if str(_PROJECT_DIR) not in sys.path:
    sys.path.insert(0, str(_PROJECT_DIR))

from suites.memblock.dcache.testbenches.load_pipe.coverage.ucagent import LoadPipeCoverage
from suites.memblock.dcache.testbenches.shared.env.ucagent_native import ucagent_native_class
from suites.memblock.dcache.testbenches.load_pipe.env.ucagent import LoadPipeEnv


@pytest.fixture
def uca_load_pipe_native_dut(request, toffee_register_dut, toffee_ut_sim_args):
    DUTLoadPipe = ucagent_native_class('load_pipe')
    seed = request.config.getoption("toffee_ut_seed")
    dut = DUTLoadPipe(*toffee_ut_sim_args(DUTLoadPipe, f"+verilator+seed+{seed}"))
    try:
        dut.xclock.AddPin(dut.clock)
        dut.reset.AsImmWrite()
        toffee_register_dut(dut)
        request.node.user_properties.append(("toffee_ut_seed", seed))
        dut.reset.Set(1)
        dut.Step(3)
        dut.reset.Set(0)
        dut.Step(2)
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
def uca_load_pipe_env(uca_load_pipe_native_dut):
    backend = XCommClockBackend(uca_load_pipe_native_dut)
    lp_env = LoadPipeEnv(uca_load_pipe_native_dut, LoadPipeCoverage(), backend=backend)
    try:
        yield lp_env
    finally:
        backend.close()
