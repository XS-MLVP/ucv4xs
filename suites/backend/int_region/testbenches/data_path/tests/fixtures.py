from __future__ import annotations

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
    directory = (ROOT / "dut" / 'data_path').resolve()
    init = directory / "__init__.py"
    if not init.is_file():
        raise FileNotFoundError(f"generated DUT package not found: {init}; run ucv build")
    alias = "_ucv_data_path_picker_dut"
    module = sys.modules.get(alias)
    if module is None:
        spec = importlib.util.spec_from_file_location(alias, init, submodule_search_locations=[str(directory)])
        if spec is None or spec.loader is None:
            raise ImportError(f"cannot load generated DUT package: {directory}")
        module = importlib.util.module_from_spec(spec)
        sys.modules[alias] = module
        spec.loader.exec_module(module)
    class_name = "DUTDataPathDut" if hasattr(module, "DUTDataPathDut") else "DUTDataPath"
    return getattr(module, class_name)(f"+verilator+seed+{_seed()}")


@pytest.fixture
def data_path_check():
    def compare(cell, *, expected, actual):
        Scoreboard(cell).check(expected=expected, actual=actual)

    return compare

"""Project-wide pytest fixtures for the real DataPath DUT."""

import pytest
from toffee import Execution, XCommClockBackend

from suites.backend.int_region.testbenches.data_path.env import DataPathEnv


@pytest.fixture
def data_path_dut(request):
    """Create, register and release one real DataPath instance per test."""
    seed = _seed()
    dut = _load_dut()
    try:
        request.node.user_properties.append(("toffee_ut_seed", seed))
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
async def data_path_env(data_path_dut):
    """Provide a clocked transaction environment bound to the real DUT."""
    data_path_dut.InitClock("clock")
    backend = XCommClockBackend(data_path_dut.GetXClock())
    try:
        async with Execution(backend) as execution:
            yield DataPathEnv(data_path_dut, execution)
    finally:
        backend.close()
