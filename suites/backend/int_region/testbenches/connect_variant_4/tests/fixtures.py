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
    directory = (ROOT / "dut" / 'connect_variant_4').resolve()
    init = directory / "__init__.py"
    if not init.is_file():
        raise FileNotFoundError(f"generated DUT package not found: {init}; run ucv build")
    alias = "_ucv_connect_variant_4_picker_dut"
    module = sys.modules.get(alias)
    if module is None:
        spec = importlib.util.spec_from_file_location(alias, init, submodule_search_locations=[str(directory)])
        if spec is None or spec.loader is None:
            raise ImportError(f"cannot load generated DUT package: {directory}")
        module = importlib.util.module_from_spec(spec)
        sys.modules[alias] = module
        spec.loader.exec_module(module)
    class_name = "DUTNewPipelineConnectPipe_4Dut" if hasattr(module, "DUTNewPipelineConnectPipe_4Dut") else "DUTNewPipelineConnectPipe_4"
    return getattr(module, class_name)(f"+verilator+seed+{_seed()}")


@pytest.fixture
def connect_variant_4_check():
    def compare(cell, *, expected, actual):
        Scoreboard(cell).check(expected=expected, actual=actual)

    return compare

"""Per-test native ownership. The environment performs clocked reset."""
import pytest



@pytest.fixture
def connect_variant_4_dut(request):
    seed = _seed()
    dut = _load_dut()
    try:
        dut.InitClock("clock")
        dut.reset.value = 1
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
def connect_variant_4_env(connect_variant_4_dut, connect_variant_4_check, request):
    from suites.backend.int_region.testbenches.connect_variant_4.env import PipeEnv
    scenarios = {m.args[0] for m in request.node.iter_markers("scenario")}

    def checked(cell, *, expected, actual):
        if "S-" + cell.split("-")[1] in scenarios:
            connect_variant_4_check(cell, expected=expected, actual=actual)
        else:
            assert actual == expected, (cell, expected, actual)

    return PipeEnv(connect_variant_4_dut, checked)
