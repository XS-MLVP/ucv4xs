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
    directory = (ROOT / "dut" / 'iq_sta_mou').resolve()
    init = directory / "__init__.py"
    if not init.is_file():
        raise FileNotFoundError(f"generated DUT package not found: {init}; run ucv build")
    alias = "_ucv_iq_sta_mou_picker_dut"
    module = sys.modules.get(alias)
    if module is None:
        spec = importlib.util.spec_from_file_location(alias, init, submodule_search_locations=[str(directory)])
        if spec is None or spec.loader is None:
            raise ImportError(f"cannot load generated DUT package: {directory}")
        module = importlib.util.module_from_spec(spec)
        sys.modules[alias] = module
        spec.loader.exec_module(module)
    class_name = "DUTIssueQueueStaMouDut" if hasattr(module, "DUTIssueQueueStaMouDut") else "DUTIssueQueueStaMou"
    return getattr(module, class_name)(f"+verilator+seed+{_seed()}")


@pytest.fixture
def iq_sta_mou_check():
    def compare(cell, *, expected, actual):
        Scoreboard(cell).check(expected=expected, actual=actual)

    return compare

import pytest

from suites.backend.int_region.testbenches.iq_sta_mou.coverage import FunctionalCoverage
from suites.backend.int_region.testbenches.iq_sta_mou.env import IssueQueueEnv


@pytest.fixture
def iq_sta_mou_dut(request):
    """Create, register, and always finish the current test's real DUT."""
    seed = _seed()
    dut = _load_dut()
    try:
        request.node.user_properties.append(("toffee_ut_seed", seed))
        yield dut
    finally:
        dut.Finish()


@pytest.fixture(name="functional_coverage")
def functional_coverage():
    return FunctionalCoverage()


@pytest.fixture
async def iq_sta_mou_env(iq_sta_mou_dut, functional_coverage):
    """Own the active Execution and close Backend before DUT Finish."""
    transaction_env = IssueQueueEnv(iq_sta_mou_dut, functional_coverage)
    async with transaction_env:
        yield transaction_env
