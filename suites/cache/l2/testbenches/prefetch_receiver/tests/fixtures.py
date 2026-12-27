"""Register native and model fixtures for PrefetchReceiver tests."""

from __future__ import annotations

import os
from collections.abc import Callable

import pytest


def pytest_configure(config):
    config.addinivalue_line("markers", "modelcheck: pure reference model self-check")


@pytest.fixture(scope="function")
def prefetch_receiver_reference_model() -> Callable[[WindowInputs], WindowOutputs]:
    """Expose the stateless answer function without acquiring native resources."""
    from suites.cache.l2.testbenches.prefetch_receiver.model import expected_window
    from suites.cache.l2.testbenches.prefetch_receiver.transactions import WindowInputs, WindowOutputs
    return expected_window


@pytest.fixture
def prefetch_receiver_requested_seed():
    """Use the Toffee runner's seed for both Python stimulus and native argv."""
    return int(os.environ.get("UCV_SEED", os.environ.get("TOFFEE_SEED", "1")))


@pytest.fixture
def prefetch_receiver_native_dut(tmp_path, monkeypatch, toffee_register_dut, prefetch_receiver_requested_seed, record_property):
    """Register a fresh combinational DUT before the caller evaluates it."""
    # Picker forwards positional arguments to DutUnifiedBase as simulator argv.
    from suites.cache.l2.dut.prefetch_receiver import DUTPrefetchReceiverDut
    # Picker opens its default waveform relative to the working directory.
    monkeypatch.chdir(tmp_path)
    dut = DUTPrefetchReceiverDut(["prefetch_receiver", f"+verilator+seed+{prefetch_receiver_requested_seed}"])
    try:
        if dut.GetCovMetrics():
            dut.SetCoverage(str(tmp_path / "coverage.dat"))
        # Let Toffee manage waveform capture for this particular test instance.
        toffee_register_dut(dut)
        # Declare the actual argv value for ToffeeUT's per-node receipt.
        record_property("toffee_ut_seed", prefetch_receiver_requested_seed)
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
async def prefetch_receiver_env(prefetch_receiver_native_dut, request):
    """Expose the stable-window API and release its claim before DUT teardown."""
    from suites.cache.l2.testbenches.prefetch_receiver.env import PrefetchReceiverAgent
    capture = request.node.get_closest_marker("selftest") is None
    async with PrefetchReceiverAgent(prefetch_receiver_native_dut, capture=capture).run() as agent:
        yield agent
