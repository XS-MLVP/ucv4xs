"""Opt-in evidence for the current native fixture ABI at stage 6.2."""

import os
from pathlib import Path
import subprocess

import pytest


@pytest.mark.selftest
def test_native_fixture_symbols(l2_cache_pipeline_native_dut):
    """Confirm the current package exports the native lifecycle and seed ABI."""
    from suites.soc.mbist.dut import l2_cache_pipeline

    assert l2_cache_pipeline_native_dut.GetSimulator() == "verilator"
    assert l2_cache_pipeline_native_dut.clock.value == 0
    assert l2_cache_pipeline_native_dut.reset.value == 0
    assert l2_cache_pipeline_native_dut.toNextPipeline_0_req.value == 0
    print(f"requested seed: {os.environ.get('TOFFEE_UT_SEED')}")
    package = Path(l2_cache_pipeline.__file__).parent
    library = package / "libUTl2_cache_pipeline.so"
    result = subprocess.run(
        ["nm", "-D", "--defined-only", str(library)],
        check=True,
        capture_output=True,
        text=True,
    )
    symbols = result.stdout
    for required in (
        "_ZN9Verilated14threadContextpEv",
        "_ZN16VerilatedContext20commandArgsPlusMatchEPKc",
        "_ZNK19VerilatedContextImp17randSeedDefault64Ev",
    ):
        assert required in symbols, f"missing current Verilator symbol: {required}"
    from suites.soc.mbist.testbenches.l2_cache_pipeline.env import PORT_FIELDS, bind_ports

    ports = bind_ports(l2_cache_pipeline_native_dut)
    assert ports is not None
    port_count = sum(len(fields) for fields in PORT_FIELDS.values())
    assert port_count == 68
    print(
        f"current native fixture ABI and {port_count} reviewed ports verified "
        f"in {library.name}"
    )
