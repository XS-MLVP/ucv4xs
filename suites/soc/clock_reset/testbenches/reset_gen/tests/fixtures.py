import importlib.util
import os
from pathlib import Path
import sys

import pytest
from toffee import Scoreboard

from suites.soc.clock_reset import ROOT


def _seed():
    value = int(os.environ.get("UCV_SEED", "1"))
    if not 0 <= value <= 4294967295:
        raise ValueError("UCV_SEED must be in 0..4294967295")
    return value


def _load_dut():
    directory = (ROOT / "dut" / 'reset_gen').resolve()
    init = directory / "__init__.py"
    if not init.is_file():
        raise FileNotFoundError(f"generated DUT package not found: {init}; run ucv build")
    alias = "_ucv_reset_gen_picker_dut"
    module = sys.modules.get(alias)
    if module is None:
        spec = importlib.util.spec_from_file_location(alias, init, submodule_search_locations=[str(directory)])
        if spec is None or spec.loader is None:
            raise ImportError(f"cannot load generated DUT package: {directory}")
        module = importlib.util.module_from_spec(spec)
        sys.modules[alias] = module
        spec.loader.exec_module(module)
    class_name = "DUTResetGenDut" if hasattr(module, "DUTResetGenDut") else "DUTResetGen"
    return getattr(module, class_name)(f"+verilator+seed+{_seed()}")


@pytest.fixture
def reset_gen_check():
    def compare(cell, *, expected, actual):
        Scoreboard(cell).check(expected=expected, actual=actual)

    return compare

import pytest



@pytest.fixture
def reset_gen_dut(request):
    """Own and register this test's DUT before the environment resets it."""
    seed = _seed()
    dut = _load_dut()
    try:
        yield dut
    finally:
        dut.Finish()


from suites.soc.clock_reset.testbenches.reset_gen.env import ResetEnv


@pytest.fixture
def reset_gen_env(reset_gen_dut, reset_gen_check):
    return ResetEnv(reset_gen_dut, reset_gen_check)
