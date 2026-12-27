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
    directory = (ROOT / "dut" / 'perf_events_module').resolve()
    init = directory / "__init__.py"
    if not init.is_file():
        raise FileNotFoundError(f"generated DUT package not found: {init}; run ucv build")
    alias = "_ucv_perf_events_module_picker_dut"
    module = sys.modules.get(alias)
    if module is None:
        spec = importlib.util.spec_from_file_location(alias, init, submodule_search_locations=[str(directory)])
        if spec is None or spec.loader is None:
            raise ImportError(f"cannot load generated DUT package: {directory}")
        module = importlib.util.module_from_spec(spec)
        sys.modules[alias] = module
        spec.loader.exec_module(module)
    class_name = "DUTPerfEventsModuleDut" if hasattr(module, "DUTPerfEventsModuleDut") else "DUTperfEventsModule"
    return getattr(module, class_name)(f"+verilator+seed+{_seed()}")


@pytest.fixture
def perf_events_module_check():
    def compare(cell, *, expected, actual):
        Scoreboard(cell).check(expected=expected, actual=actual)

    return compare

import pytest



@pytest.fixture
def perf_events_module_dut(request):
    """Own and register this test's DUT before the environment resets it."""
    seed = _seed()
    dut = _load_dut()
    try:
        yield dut
    finally:
        dut.Finish()


from toffee import Execution, XCommClockBackend
from suites.backend.ctrl.testbenches.perf_events_module.env import Environment


@pytest.fixture
async def perf_events_module_env(perf_events_module_dut, request):
    agent = Environment(perf_events_module_dut)
    backend = XCommClockBackend(perf_events_module_dut.GetXClock())
    try:
        async with Execution(backend):
            if getattr(request, "param", None) == "cold":
                from toffee import CombStable
                agent.bus.inputs.drive(dict(reset=0, wen=0, data=0))
                await CombStable()
            await agent.cycle(1, 0, 0, 0)
            yield agent
    finally:
        backend.close()
