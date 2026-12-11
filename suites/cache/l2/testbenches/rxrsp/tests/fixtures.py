"""The sole pytest fixture registration point for RXRSP."""

import os
import pytest

from suites.cache.l2.testbenches.rxrsp.env import RxrspEnv
from suites.cache.l2.testbenches.rxrsp.model import RxrspModelSession


def pytest_configure(config):
    config.addinivalue_line("markers", "envcheck: exercise the RXRSP verification environment")
    config.addinivalue_line("markers", "modelcheck: exercise the independent RXRSP reference model")


@pytest.fixture
def rxrsp_rxrsp_model():
    """Give each test an isolated input-history model session."""
    return RxrspModelSession()


@pytest.fixture
def rxrsp_native_dut(request, toffee_register_dut, tmp_path):
    """Register the native build before the environment's first evaluation."""
    seed = int(os.environ.get("UCV_SEED", "1"))
    argv = ["rxrsp", f"+verilator+seed+{seed}"]
    from suites.cache.l2.dut.rxrsp import DUTRxrspDut

    dut = DUTRxrspDut(argv)
    dut.dut.SetWaveform(str(tmp_path / "rxrsp.fst"))
    try:
        toffee_register_dut(dut)
        # ToffeeUT collects this declaration from the pytest case report.
        request.node.user_properties.append(("toffee_ut_seed", seed))
        if request.node.get_closest_marker("random") is not None:
            print(f"RXRSP native constructor argv={argv!r}")
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
async def rxrsp_env(request, rxrsp_native_dut):
    """Own the execution lifetime before the dependency releases the native DUT."""
    capture = request.node.get_closest_marker("selftest") is None
    async with RxrspEnv(rxrsp_native_dut, capture=capture) as environment:
        yield environment
