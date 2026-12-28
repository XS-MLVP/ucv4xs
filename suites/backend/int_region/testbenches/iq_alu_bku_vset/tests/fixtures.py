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
    directory = (ROOT / "dut" / 'iq_alu_bku_vset').resolve()
    init = directory / "__init__.py"
    if not init.is_file():
        raise FileNotFoundError(f"generated DUT package not found: {init}; run ucv build")
    alias = "_ucv_iq_alu_bku_vset_picker_dut"
    module = sys.modules.get(alias)
    if module is None:
        spec = importlib.util.spec_from_file_location(alias, init, submodule_search_locations=[str(directory)])
        if spec is None or spec.loader is None:
            raise ImportError(f"cannot load generated DUT package: {directory}")
        module = importlib.util.module_from_spec(spec)
        sys.modules[alias] = module
        spec.loader.exec_module(module)
    class_name = "DUTIssueQueueAluBkuVsetDut" if hasattr(module, "DUTIssueQueueAluBkuVsetDut") else "DUTIssueQueueAluBkuVset"
    return getattr(module, class_name)(f"+verilator+seed+{_seed()}")


@pytest.fixture
def iq_alu_bku_vset_check():
    def compare(cell, *, expected, actual):
        Scoreboard(cell).check(expected=expected, actual=actual)

    return compare

"""Pytest fixture registration for IssueQueueAluBkuVset verification."""

import pytest

from suites.backend.int_region.testbenches.iq_alu_bku_vset.env import IssueQueueEnv


@pytest.fixture
def iq_alu_bku_vset_dut(request):
    """Create, register, and always release one native DUT per test."""

    seed = _seed()
    dut = _load_dut()
    try:
        request.node.user_properties.append(("toffee_ut_seed", seed))
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
async def iq_alu_bku_vset_env(iq_alu_bku_vset_dut):
    """Expose the transactional environment and close it before the DUT."""

    environment = IssueQueueEnv(iq_alu_bku_vset_dut)
    await environment.start()
    try:
        yield environment
    finally:
        await environment.aclose()
