"""Self-check that the root native_dut fixture yields the real compiled DUT."""

import pytest

try:
    from ut_project.dut.UncacheEntry import DUTUncacheEntry
except ImportError:  # pragma: no cover - depends on pytest invocation root
    from dut.UncacheEntry import DUTUncacheEntry


@pytest.mark.selftest
def test_native_dut_fixture_returns_compiled_dut(native_dut):
    assert isinstance(native_dut, DUTUncacheEntry)
    assert native_dut.SIMULATOR == "verilator"
    assert native_dut.GetSimulator() == "verilator"
    # Real compiled package exposes the generated top-level pins.
    assert native_dut.io_req_valid is not None
    assert native_dut.io_allocated is not None
