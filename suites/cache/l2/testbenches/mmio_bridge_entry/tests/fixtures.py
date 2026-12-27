"""Register the real native DUT fixture and input-only model fixture."""

from __future__ import annotations

import os

from types import SimpleNamespace

import pytest



@pytest.fixture
def mmio_bridge_entry_reference_model():
    """Provide input-only answers with fresh per-case error state."""
    from suites.cache.l2.testbenches.mmio_bridge_entry.model import ResponseErrors, clean_read_response, clean_rx_data, tx_request, upstream_response, write_data
    return SimpleNamespace(
        errors=ResponseErrors(),
        clean_read_response=clean_read_response,
        clean_rx_data=clean_rx_data,
        tx_request=tx_request,
        upstream_response=upstream_response,
        write_data=write_data,
    )


@pytest.fixture
def mmio_bridge_entry_native_dut(toffee_register_dut, request, record_property):
    """Create, register, clock, and always finish one real DUT per case."""
    from suites.cache.l2.dut.mmio_bridge_entry import DUTMmioBridgeEntryDut
    seed = request.config.getoption("toffee_ut_seed", default=int(os.environ.get("UCV_SEED", "1")))
    dut = DUTMmioBridgeEntryDut(["mmio_bridge_entry", f"+verilator+seed+{seed}"])
    try:
        toffee_register_dut(dut)
        record_property("toffee_ut_seed", seed)
        dut.InitClock("clock")
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
async def mmio_bridge_entry_env(mmio_bridge_entry_native_dut, request):
    """Provide the single transaction environment for each test case."""
    from suites.cache.l2.testbenches.mmio_bridge_entry.env import BridgeEnv
    capture = request.node.get_closest_marker("selftest") is None
    async with BridgeEnv(mmio_bridge_entry_native_dut, capture=capture).start() as bridge:
        yield bridge
