"""Self-test the registered native simulator and its fixture lifecycle."""

import os

import pytest


@pytest.mark.selftest
async def test_native_fixture_starts(cdp_prefetcher_native_dut, cdp_prefetcher_execution, cdp_prefetcher_quiet_startup_cdp):
    """Check the default fixture and cold-start reset in all native modes."""
    assert cdp_prefetcher_execution is not None
    assert cdp_prefetcher_native_dut.SIMULATOR == "verilator"
    assert cdp_prefetcher_native_dut.reset.value == 0
    assert cdp_prefetcher_native_dut.io_enable.value == 0
    assert cdp_prefetcher_native_dut.io_tlbReq_resp_valid.value == 0

    # Seven pinned L2Top captures assert reset at indices 0 through 8.
    reset_rises, quiet_rises = 9, 68
    root = "CdpPrefetcherDut_top.CDPPrefetcher.vpnTable."
    for mode in (0, 1, 2):
        with cdp_prefetcher_quiet_startup_cdp(mode) as dut:
            count = dut.GetInternalSignal(root + "refreshCnt")
            valid = [
                dut.GetInternalSignal(root + f"validArray_{main}_{way}_{sub}")
                for main in range(4) for way in range(4) for sub in range(4)
            ]
            assert count.mWidth == 32
            assert all(max(1, pin.mWidth) == 1 for pin in valid)
            assert dut.GetXClock().GetHalfTick() == 0
            if mode in (0, 1):
                assert int(count.value) == mode * 0xFFFFFFFF, mode
                assert [int(pin.value) for pin in valid] == [mode] * 64, mode

            for rise in range(1, reset_rises + quiet_rises + 1):
                if rise == reset_rises + 1:
                    dut.reset.value = 0
                dut.Step(1)
                assert dut.GetXClock().GetHalfTick() == 2 * rise, (mode, rise)
                assert dut.reset.value == int(rise <= reset_rises), (mode, rise)
                assert count.value == 0, (mode, rise, count.value)
                assert all(pin.value == 0 for pin in valid), (mode, rise)
                if rise > reset_rises:
                    assert not dut.io_tlbReq_req_valid.value, (mode, rise)
                    assert not dut.io_pftReq_valid.value, (mode, rise)


@pytest.mark.selftest
def test_native_fixture_finishes_after_setup_error(monkeypatch, request):
    """Check the native constructor argv and Finish after a clock setup error."""
    from suites.cache.l2.dut.cdp_prefetcher import DUTCdpPrefetcherDut

    original_init = DUTCdpPrefetcherDut.__init__
    original_finish = DUTCdpPrefetcherDut.Finish
    events = []

    def observe_init(dut, argv):
        original_init(dut, argv)
        events.append(("init", argv))

    def fail_clock_setup(dut, clock):
        events.append(("clock", clock))
        raise RuntimeError("injected clock setup error")

    def observe_finish(dut):
        original_finish(dut)
        events.append(("finish", None))

    monkeypatch.setattr(DUTCdpPrefetcherDut, "__init__", observe_init)
    monkeypatch.setattr(DUTCdpPrefetcherDut, "InitClock", fail_clock_setup)
    monkeypatch.setattr(DUTCdpPrefetcherDut, "Finish", observe_finish)

    with pytest.raises(RuntimeError, match="^injected clock setup error$"):
        request.getfixturevalue('cdp_prefetcher_native_dut')

    cdp_prefetcher_seed = request.config.getoption("toffee_ut_seed", default=int(os.environ.get("UCV_SEED", "1")))
    expected_seed = 1 if cdp_prefetcher_seed is None else cdp_prefetcher_seed
    assert events == [
        ("init", ["cdp_prefetcher", f"+verilator+seed+{expected_seed}"]),
        ("clock", "clock"),
        ("finish", None),
    ]
