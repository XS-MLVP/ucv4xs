"""Self-test for the root native_dut fixture wiring.

These checks verify fixture identity, package source, and declared seed wiring;
they are not DUT functional credit.
"""

from pathlib import Path
import sys

import pytest

from ut_project.dut.SbufferData import DUTSbufferData


@pytest.mark.selftest
def test_native_dut_fixture_identity(native_dut, request):
    """native_dut must be a fresh instance of the real compiled package class."""
    assert type(native_dut) is DUTSbufferData
    assert native_dut.SIMULATOR == "verilator"
    module = sys.modules[DUTSbufferData.__module__]
    module_path = Path(module.__file__).resolve()
    expected = (Path(__file__).resolve().parents[1] / "dut" / "SbufferData" / "__init__.py")
    assert module_path == expected

    seed = request.config.getoption("toffee_ut_seed")
    if seed is not None:
        assert ("toffee_ut_seed", seed) in request.node.user_properties
