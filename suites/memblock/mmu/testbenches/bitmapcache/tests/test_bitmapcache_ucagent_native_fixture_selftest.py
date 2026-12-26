"""Self-check that the root native_dut fixture exposes the compiled DUT package."""

import pytest

from suites.memblock.mmu.testbenches.shared.env.ucagent_native import ucagent_native_class


@pytest.mark.selftest
def test_native_dut_is_compiled_bitmapcache(uca_bitmapcache_native_dut):
    """The fixture must hand each test a real DUTBitmapCache from this build."""
    native_dut = uca_bitmapcache_native_dut
    assert type(native_dut) is ucagent_native_class("bitmapcache", "BitmapCacheDut")
    assert type(native_dut).__module__ == ucagent_native_class("bitmapcache", "BitmapCacheDut").__module__
    assert native_dut.GetSimulator() == "verilator"
    assert native_dut.io_req_valid is not None
    assert native_dut.io_resp_valid is not None
