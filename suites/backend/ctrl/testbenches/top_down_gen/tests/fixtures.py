import importlib.util
import os
from pathlib import Path
import sys

import pytest
from toffee import Scoreboard

from suites.backend.ctrl import ROOT


def _seed():
    value = int(os.environ.get("UCV_SEED", "1"))
    if not 0 <= value <= 4294967295:
        raise ValueError("UCV_SEED must be in 0..4294967295")
    return value


def _load_dut():
    directory = (ROOT / "dut" / 'top_down_gen').resolve()
    init = directory / "__init__.py"
    if not init.is_file():
        raise FileNotFoundError(f"generated DUT package not found: {init}; run ucv build")
    alias = "_ucv_top_down_gen_picker_dut"
    module = sys.modules.get(alias)
    if module is None:
        spec = importlib.util.spec_from_file_location(alias, init, submodule_search_locations=[str(directory)])
        if spec is None or spec.loader is None:
            raise ImportError(f"cannot load generated DUT package: {directory}")
        module = importlib.util.module_from_spec(spec)
        sys.modules[alias] = module
        spec.loader.exec_module(module)
    class_name = "DUTTopDownGenDut" if hasattr(module, "DUTTopDownGenDut") else "DUTTopDownGen"
    return getattr(module, class_name)(f"+verilator+seed+{_seed()}")


@pytest.fixture
def top_down_gen_check():
    def compare(cell, *, expected, actual):
        Scoreboard(cell).check(expected=expected, actual=actual)

    return compare

import pytest



@pytest.fixture
def top_down_gen_dut(request):
    """Own and register this test's DUT before the environment fills its unreset pipeline."""
    seed = _seed()
    dut = _load_dut()
    try:
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
def top_down_gen_env(top_down_gen_dut, top_down_gen_check, request):
    from suites.backend.ctrl.testbenches.top_down_gen.env import Environment
    scenario = request.node.get_closest_marker("scenario").args[0]
    return Environment(top_down_gen_dut, top_down_gen_check, scenario.removeprefix("SC-"))
