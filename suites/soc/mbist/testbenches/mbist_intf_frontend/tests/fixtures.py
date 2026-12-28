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
    directory = (ROOT / "dut" / 'mbist_intf_frontend').resolve()
    init = directory / "__init__.py"
    if not init.is_file():
        raise FileNotFoundError(f"generated DUT package not found: {init}; run ucv build")
    alias = "_ucv_mbist_intf_frontend_picker_dut"
    module = sys.modules.get(alias)
    if module is None:
        spec = importlib.util.spec_from_file_location(alias, init, submodule_search_locations=[str(directory)])
        if spec is None or spec.loader is None:
            raise ImportError(f"cannot load generated DUT package: {directory}")
        module = importlib.util.module_from_spec(spec)
        sys.modules[alias] = module
        spec.loader.exec_module(module)
    class_name = "DUTMbistIntfFrontendDut" if hasattr(module, "DUTMbistIntfFrontendDut") else "DUTMbistIntfFrontend"
    return getattr(module, class_name)(f"+verilator+seed+{_seed()}")


@pytest.fixture
def mbist_intf_frontend_check():
    def compare(cell, *, expected, actual):
        Scoreboard(cell).check(expected=expected, actual=actual)

    return compare

import pytest



@pytest.fixture
def mbist_intf_frontend_dut(request):
    seed = _seed()
    dut = _load_dut()
    try:
        # No reset pin. The first transaction drives every input.
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
def mbist_intf_frontend_env(mbist_intf_frontend_dut, mbist_intf_frontend_check):
    from suites.soc.mbist.testbenches.mbist_intf_frontend.env import Frontend
    return Frontend(mbist_intf_frontend_dut, mbist_intf_frontend_check)
