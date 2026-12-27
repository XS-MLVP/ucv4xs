"""Root pytest fixtures for the TXSNP native DUT and reference model."""

import os
import pytest
from toffee import Scoreboard

from suites.cache.llc.testbenches.txsnp.checker import TXSNPChecker
from suites.cache.llc.testbenches.txsnp.env import TXSNPEnv, initialize_idle
from suites.cache.llc.testbenches.txsnp.model import REFERENCE_PLAN, TXSNPPlan


def pytest_configure(config):
    config.addinivalue_line("markers", "modelcheck: check the fixed-answer model and checker")


@pytest.fixture
def txsnp_reference_model() -> tuple[TXSNPPlan, TXSNPChecker]:
    """Share the frozen answers and allocate a fresh, unbound checker per case."""
    return REFERENCE_PLAN, TXSNPChecker(Scoreboard("txsnp.modelcheck"))


@pytest.fixture
def txsnp_native_dut(request, toffee_register_dut, tmp_path):
    """Construct, register, initialize, and reliably finish one native TXSNP."""
    seed = int(os.environ.get("UCV_SEED", "1"))
    argv = ["txsnp", f"+verilator+seed+{seed}"]
    from suites.cache.llc.dut.txsnp import DUTTxsnpDut

    dut = DUTTxsnpDut(argv)
    dut.dut.SetWaveform(str(tmp_path / "txsnp.fst"))
    try:
        if request.node.get_closest_marker("random") is not None:
            request.node.user_properties.append(("toffee_ut_seed", seed))
            print(f"TXSNP native pytest seed={seed}, Picker constructor argv={argv!r}")
        toffee_register_dut(dut)
        dut._txsnp_binding = initialize_idle(dut)
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
def txsnp_env(txsnp_native_dut, request):
    """Provide a fresh transaction agent over the registered native instance."""
    with TXSNPEnv(
        txsnp_native_dut,
        functional_coverage=request.node.get_closest_marker("selftest") is None,
    ) as txsnp_env:
        yield txsnp_env
