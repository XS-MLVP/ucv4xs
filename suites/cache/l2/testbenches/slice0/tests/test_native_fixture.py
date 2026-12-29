"""Environment self-check for the native DUT fixture."""

import os

import inspect
from pathlib import Path
from suites.cache.l2 import ROOT

import pytest

from suites.cache.l2.dut.slice0 import DUTSliceDut


@pytest.mark.selftest
@pytest.mark.envcheck
def test_native_dut_fixture_identity(slice0_native_dut, request):
    """Verify the fixture exposes the compiled Slice package and requested seed."""
    source = Path(inspect.getsourcefile(DUTSliceDut)).resolve()
    expected_source = (ROOT / "dut/slice0/__init__.py").resolve()
    seed = request.config.getoption("toffee_ut_seed", default=int(os.environ.get("UCV_SEED", "1")))

    assert type(slice0_native_dut) is DUTSliceDut
    assert DUTSliceDut.__module__ == "suites.cache.l2.dut.slice0"
    assert source == expected_source
    assert slice0_native_dut.SIMULATOR == "verilator"
    assert slice0_native_dut.dut is not None
    assert ("toffee_ut_seed", seed) in request.node.user_properties
