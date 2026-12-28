import importlib.util
import os
from pathlib import Path
import sys

import pytest
from toffee import Scoreboard

from suites.backend.vec_region import ROOT


def _seed():
    value = int(os.environ.get("UCV_SEED", "1"))
    if not 0 <= value <= 4294967295:
        raise ValueError("UCV_SEED must be in 0..4294967295")
    return value


def _load_dut():
    directory = (ROOT / "dut" / 'nf_mapped_elem_idx').resolve()
    init = directory / "__init__.py"
    if not init.is_file():
        raise FileNotFoundError(f"generated DUT package not found: {init}; run ucv build")
    alias = "_ucv_nf_mapped_elem_idx_picker_dut"
    module = sys.modules.get(alias)
    if module is None:
        spec = importlib.util.spec_from_file_location(alias, init, submodule_search_locations=[str(directory)])
        if spec is None or spec.loader is None:
            raise ImportError(f"cannot load generated DUT package: {directory}")
        module = importlib.util.module_from_spec(spec)
        sys.modules[alias] = module
        spec.loader.exec_module(module)
    class_name = "DUTNfMappedElemIdxDut" if hasattr(module, "DUTNfMappedElemIdxDut") else "DUTNfMappedElemIdx"
    return getattr(module, class_name)(f"+verilator+seed+{_seed()}")


@pytest.fixture
def nf_mapped_elem_idx_check():
    def compare(cell, *, expected, actual):
        Scoreboard(cell).check(expected=expected, actual=actual)

    return compare

import pytest



@pytest.fixture
def nf_mapped_elem_idx_dut(request):
    """Own and register this test's DUT for this stateless mapping."""
    seed = _seed()
    dut = _load_dut()
    try:
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
def nf_mapped_elem_idx_env(nf_mapped_elem_idx_dut, nf_mapped_elem_idx_check):
    from suites.backend.vec_region.testbenches.nf_mapped_elem_idx.env import Environment
    return Environment(nf_mapped_elem_idx_dut, nf_mapped_elem_idx_check)
