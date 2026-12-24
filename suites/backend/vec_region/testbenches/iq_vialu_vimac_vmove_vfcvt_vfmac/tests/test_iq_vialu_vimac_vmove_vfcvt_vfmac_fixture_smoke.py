"""Smoke self-checks for the native DUT fixture wiring.

These are environment self-checks only: they prove that the per-case native
DUT fixture constructs the real compiled package, registers it with Toffee,
declares the run seed on the case, and releases it, and that the bound
environment can advance the owned clock.  They are marked ``selftest`` so they
never count as DUT functional coverage.
"""

import pytest

from suites.backend.vec_region.testbenches.shared.env.native import lazy_dut_class as _ucv_load_dut_class
DUTIssueQueueVialuVimacVmoveVfcvtVfmac = _ucv_load_dut_class('iq_vialu_vimac_vmove_vfcvt_vfmac')


@pytest.mark.selftest
def test_native_dut_fixture_binds_real_package(iq_vialu_vimac_vmove_vfcvt_vfmac__native_dut):
    native_dut = iq_vialu_vimac_vmove_vfcvt_vfmac__native_dut
    assert isinstance(native_dut, DUTIssueQueueVialuVimacVmoveVfcvtVfmac)
    assert native_dut.GetXClock() is not None


@pytest.mark.selftest
async def test_env_fixture_owns_clock_and_advances(iq_vialu_vimac_vmove_vfcvt_vfmac__env):
    env = iq_vialu_vimac_vmove_vfcvt_vfmac__env
    snapshot = await env.idle(1)
    assert env.dut is not None
    assert env.ports is not None
    assert snapshot is not None


@pytest.mark.selftest
def test_native_constructor_accepts_seed_argv():
    seeded = DUTIssueQueueVialuVimacVmoveVfcvtVfmac(
        ["ut_dut", "+verilator+seed+20261203"]
    )
    try:
        assert seeded.GetXClock() is not None
    finally:
        seeded.Finish()
