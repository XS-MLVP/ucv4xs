"""Check the real Picker port map and Toffee input claim boundary."""

import pytest

from suites.cache.l2.testbenches.stash_prefetcher.env import bind_driver, bind_ports
from suites.cache.l2.testbenches.stash_prefetcher.env.bundle import DRIVEN, PORTS


@pytest.mark.selftest
@pytest.mark.envcheck
def test_live_export_shape(stash_prefetcher_native_dut):
    ports = bind_ports(stash_prefetcher_native_dut)
    assert len(PORTS) == 26
    assert tuple(ports.drive_pins()) == DRIVEN
    assert len(DRIVEN) == 7


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_conflicting_input_claim_fails_and_releases(stash_prefetcher_native_dut):
    from toffee import Execution, XCommClockBackend

    backend = XCommClockBackend(stash_prefetcher_native_dut.GetXClock())
    try:
        async with Execution(backend):
            _, first = bind_driver(stash_prefetcher_native_dut)
            async with first:
                with pytest.raises(RuntimeError, match="claim|owner|already"):
                    _, second = bind_driver(stash_prefetcher_native_dut)
                    async with second:
                        pass
            _, replacement = bind_driver(stash_prefetcher_native_dut)
            async with replacement:
                assert replacement is not first
    finally:
        backend.close()
