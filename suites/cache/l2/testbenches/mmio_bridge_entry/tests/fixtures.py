import os
"""Register the native environment and input-only model fixtures."""

from types import SimpleNamespace

import pytest

from suites.cache.l2.testbenches.mmio_bridge_entry.env import BridgeEnv
from suites.cache.l2.testbenches.mmio_bridge_entry.env.bundle import evaluate_startup
from suites.cache.l2.testbenches.mmio_bridge_entry.model import ResponseErrors, clean_read_response, clean_rx_data, upstream_response, write_data


@pytest.fixture
def mmio_reference_model():
    """Provide input-only answers with a fresh immutable error baseline per case."""
    return SimpleNamespace(
        errors=ResponseErrors(),
        clean_read_response=clean_read_response,
        clean_rx_data=clean_rx_data,
        upstream_response=upstream_response,
        write_data=write_data,
    )


@pytest.fixture
def mmio_native_dut(toffee_register_dut, request, record_property, tmp_path):
    """Register the real DUT and bind its clock before creating an Execution."""
    from suites.cache.l2.dut.mmio_bridge_entry import DUTMmioBridgeEntryDut as DUTmmio_bridge_entry

    seed = int(os.environ.get("UCV_SEED", "1"))
    dut = DUTmmio_bridge_entry(["mmio_bridge_entry", f"+verilator+seed+{seed}"],
        waveform_filename=str(tmp_path / "mmio_bridge_entry.fst"),
        coverage_filename=str(tmp_path / "mmio_bridge_entry.dat"))
    try:
        toffee_register_dut(dut)
        record_property("toffee_ut_seed", seed)
        dut.InitClock("clock")
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
async def mmio_env(mmio_native_dut, request):
    """Register the transaction fixture at the one project pytest root."""
    startup = getattr(request, "param", None)
    if startup is not None:
        if startup not in ("quiet-first", "reset-first"):
            raise ValueError(f"unknown startup mode: {startup}")
        evaluate_startup(mmio_native_dut, reset_active=startup == "reset-first")
    capture = request.node.get_closest_marker("selftest") is None
    async with BridgeEnv(mmio_native_dut, capture=capture).start() as bridge:
        yield bridge


from random import Random


@pytest.fixture
def mmio_scenario_random(request, record_property):
    """Use a reproducible stream per collected node, independent of selection order."""
    run_seed = int(os.environ.get("UCV_SEED", "1"))
    python_seed = f"{run_seed}:{request.node.name}"
    record_property("toffee_ut_python_seed", python_seed)
    print(f"Python random seed: {python_seed}")
    return Random(python_seed)
