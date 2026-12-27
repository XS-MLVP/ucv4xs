import importlib.util
import os
from pathlib import Path
import sys

import pytest
from toffee import Scoreboard

from suites.soc.mbist import ROOT


def _seed():
    value = int(os.environ.get("UCV_SEED", "1"))
    if not 0 <= value <= 4294967295:
        raise ValueError("UCV_SEED must be in 0..4294967295")
    return value


def _load_dut():
    directory = (ROOT / "dut" / 'mbist_pipe_frontend').resolve()
    init = directory / "__init__.py"
    if not init.is_file():
        raise FileNotFoundError(f"generated DUT package not found: {init}; run ucv build")
    alias = "_ucv_mbist_pipe_frontend_picker_dut"
    module = sys.modules.get(alias)
    if module is None:
        spec = importlib.util.spec_from_file_location(alias, init, submodule_search_locations=[str(directory)])
        if spec is None or spec.loader is None:
            raise ImportError(f"cannot load generated DUT package: {directory}")
        module = importlib.util.module_from_spec(spec)
        sys.modules[alias] = module
        spec.loader.exec_module(module)
    class_name = "DUTMbistPipeFrontendDut" if hasattr(module, "DUTMbistPipeFrontendDut") else "DUTMbistPipeFrontend"
    return getattr(module, class_name)(f"+verilator+seed+{_seed()}")


@pytest.fixture
def mbist_pipe_frontend_check():
    def compare(cell, *, expected, actual):
        Scoreboard(cell).check(expected=expected, actual=actual)

    return compare

"""Shared pytest fixtures for the MbistPipeFrontend verification project."""

import pytest

from suites.soc.mbist.testbenches.mbist_pipe_frontend.env import MbistEnv


@pytest.fixture
def mbist_pipe_frontend_dut(request):
    """Create, register, and always release this test's native DUT instance."""
    seed = _seed()
    simulator_args = []
    if seed is not None:
        simulator_args.append(f"+verilator+seed+{seed}")

    dut = _load_dut()
    if seed is not None:
        request.node.user_properties.append(("toffee_ut_seed", seed))
    try:
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
async def mbist_pipe_frontend_env(mbist_pipe_frontend_dut, mbist_pipe_frontend_check):
    """Provide one transaction environment over the registered native DUT."""
    async with MbistEnv(mbist_pipe_frontend_dut, mbist_pipe_frontend_check) as environment:
        yield environment
