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
    directory = (ROOT / "dut" / 'iq_alu_div_brh_njmp').resolve()
    init = directory / "__init__.py"
    if not init.is_file():
        raise FileNotFoundError(f"generated DUT package not found: {init}; run ucv build")
    alias = "_ucv_iq_alu_div_brh_njmp_picker_dut"
    module = sys.modules.get(alias)
    if module is None:
        spec = importlib.util.spec_from_file_location(alias, init, submodule_search_locations=[str(directory)])
        if spec is None or spec.loader is None:
            raise ImportError(f"cannot load generated DUT package: {directory}")
        module = importlib.util.module_from_spec(spec)
        sys.modules[alias] = module
        spec.loader.exec_module(module)
    class_name = "DUTIssueQueueAluDivBrhNjmpDut" if hasattr(module, "DUTIssueQueueAluDivBrhNjmpDut") else "DUTIssueQueueAluDivBrhNjmp"
    return getattr(module, class_name)(f"+verilator+seed+{_seed()}")


@pytest.fixture
def iq_alu_div_brh_njmp_check():
    def compare(cell, *, expected, actual):
        Scoreboard(cell).check(expected=expected, actual=actual)

    return compare

"""Native Picker DUT fixture for IssueQueueAluDivBrhNjmp."""

import pytest

from suites.backend.int_region.testbenches.iq_alu_div_brh_njmp.env import IssueQueueEnv


@pytest.fixture
def iq_alu_div_brh_njmp_dut(request):
    """Create, register, and deterministically release one real DUT per test."""
    seed = _seed()
    dut = _load_dut()
    try:
        dut.InitClock("clock")
        request.node.user_properties.append(("toffee_ut_seed", seed))
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
async def iq_alu_div_brh_njmp_env(iq_alu_div_brh_njmp_dut):
    """Provide one reset, execution-owned transaction environment per test."""
    async with IssueQueueEnv(iq_alu_div_brh_njmp_dut) as transaction_env:
        yield transaction_env
