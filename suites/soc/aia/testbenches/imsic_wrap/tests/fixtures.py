import importlib.util
import os
from pathlib import Path
import sys

import pytest
from toffee import Scoreboard

from suites.soc.aia import ROOT


def _seed():
    value = int(os.environ.get("UCV_SEED", "1"))
    if not 0 <= value <= 4294967295:
        raise ValueError("UCV_SEED must be in 0..4294967295")
    return value


def _load_dut():
    directory = (ROOT / "dut" / 'imsic_wrap').resolve()
    init = directory / "__init__.py"
    if not init.is_file():
        raise FileNotFoundError(f"generated DUT package not found: {init}; run ucv build")
    alias = "_ucv_imsic_wrap_picker_dut"
    module = sys.modules.get(alias)
    if module is None:
        spec = importlib.util.spec_from_file_location(alias, init, submodule_search_locations=[str(directory)])
        if spec is None or spec.loader is None:
            raise ImportError(f"cannot load generated DUT package: {directory}")
        module = importlib.util.module_from_spec(spec)
        sys.modules[alias] = module
        spec.loader.exec_module(module)
    class_name = "DUTIMSIC_WRAPDut" if hasattr(module, "DUTIMSIC_WRAPDut") else "DUTIMSIC_WRAP"
    return getattr(module, class_name)(f"+verilator+seed+{_seed()}")


@pytest.fixture
def imsic_wrap_check():
    def compare(cell, *, expected, actual):
        Scoreboard(cell).check(expected=expected, actual=actual)

    return compare

import pytest



@pytest.fixture
def imsic_wrap_dut(request):
    seed = _seed()
    dut = _load_dut()
    try:
        dut.InitClock("clock")
        for name in ("fromCSR_addr_valid", "fromCSR_wdata_valid", "fromCSR_claims_0",
                     "fromCSR_claims_1", "fromCSR_claims_2", "msiio_vld_req"):
            getattr(dut, name).value = 0
        dut.reset.value = 1
        dut.Step(4)
        dut.reset.value = 0
        dut.Step(4)
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
async def imsic_wrap_env(imsic_wrap_dut):
    from suites.soc.aia.testbenches.imsic_wrap.env import machine_file_session

    async with machine_file_session(imsic_wrap_dut) as session:
        yield session
