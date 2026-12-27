import importlib.util
import os
from pathlib import Path
import sys

import pytest
from toffee import Scoreboard

from suites.backend.int_region import ROOT


def _seed():
    value = int(os.environ.get("UCV_SEED", "1"))
    if not 0 <= value <= 4294967295:
        raise ValueError("UCV_SEED must be in 0..4294967295")
    return value


def _load_dut():
    directory = (ROOT / "dut" / 'connect_variant_2').resolve()
    init = directory / "__init__.py"
    if not init.is_file():
        raise FileNotFoundError(f"generated DUT package not found: {init}; run ucv build")
    alias = "_ucv_connect_variant_2_picker_dut"
    module = sys.modules.get(alias)
    if module is None:
        spec = importlib.util.spec_from_file_location(alias, init, submodule_search_locations=[str(directory)])
        if spec is None or spec.loader is None:
            raise ImportError(f"cannot load generated DUT package: {directory}")
        module = importlib.util.module_from_spec(spec)
        sys.modules[alias] = module
        spec.loader.exec_module(module)
    class_name = "DUTNewPipelineConnectPipe_2Dut" if hasattr(module, "DUTNewPipelineConnectPipe_2Dut") else "DUTNewPipelineConnectPipe_2"
    return getattr(module, class_name)(f"+verilator+seed+{_seed()}")


@pytest.fixture
def connect_variant_2_check():
    def compare(cell, *, expected, actual):
        Scoreboard(cell).check(expected=expected, actual=actual)

    return compare

import pytest


@pytest.fixture
def connect_variant_2_dut(request):
    seed = _seed()
    dut = _load_dut()
    try:
        dut.InitClock("clock")
        dut.io_in_valid.value = 0
        dut.io_isFlush.value = 0
        dut.io_rightOutFire.value = 0
        dut.reset.value = 1
        dut.Step(2)
        dut.reset.value = 0
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
def connect_variant_2_env(connect_variant_2_dut, connect_variant_2_check):
    from suites.backend.int_region.testbenches.connect_variant_2.env import PipeEnv
    from suites.backend.int_region.testbenches.connect_variant_2.coverage import PipeCoverage
    return PipeEnv(connect_variant_2_dut, PipeCoverage(), connect_variant_2_check)
