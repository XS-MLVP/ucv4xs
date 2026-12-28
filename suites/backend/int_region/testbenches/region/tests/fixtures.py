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
    directory = (ROOT / "dut" / 'region').resolve()
    init = directory / "__init__.py"
    if not init.is_file():
        raise FileNotFoundError(f"generated DUT package not found: {init}; run ucv build")
    alias = "_ucv_region_picker_dut"
    module = sys.modules.get(alias)
    if module is None:
        spec = importlib.util.spec_from_file_location(alias, init, submodule_search_locations=[str(directory)])
        if spec is None or spec.loader is None:
            raise ImportError(f"cannot load generated DUT package: {directory}")
        module = importlib.util.module_from_spec(spec)
        sys.modules[alias] = module
        spec.loader.exec_module(module)
    class_name = "DUTRegionDut" if hasattr(module, "DUTRegionDut") else "DUTRegion"
    return getattr(module, class_name)(f"+verilator+seed+{_seed()}")


@pytest.fixture
def region_check():
    def compare(cell, *, expected, actual):
        Scoreboard(cell).check(expected=expected, actual=actual)

    return compare

"""Shared pytest fixtures for the Region testbench."""

import pytest

from suites.backend.int_region.testbenches.region.env import RegionEnv


@pytest.fixture
def region_dut(request):
    """Own one freshly constructed Region DUT for each test."""
    seed = _seed()
    dut = _load_dut()
    try:
        request.node.user_properties.append(("toffee_ut_seed", seed))
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
async def region_env(region_dut, region_check):
    """Provide one reset, transaction-level Region environment per case."""
    environment = RegionEnv(region_dut, ut_check=region_check)
    await environment.open()
    try:
        await environment.reset()
        yield environment
    finally:
        await environment.close()
