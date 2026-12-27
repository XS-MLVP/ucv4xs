"""Root fixtures for isolated real RXSNP native sessions."""

from __future__ import annotations

import os

import pytest



@pytest.fixture
def rxsnp_reference_model():
    """Yield a fresh independent ledger and clear it after every test path."""
    from suites.cache.l2.testbenches.rxsnp.model import RxsnpModel, expected_snoop
    model = RxsnpModel()
    try:
        yield model
    finally:
        model.close()


@pytest.fixture
def rxsnp_reference_expected():
    """Expose the independent source-to-expected answer projection."""
    from suites.cache.l2.testbenches.rxsnp.model import RxsnpModel, expected_snoop
    return expected_snoop


@pytest.fixture(scope="function")
def rxsnp_native_seed(request):
    """Resolve one requested seed for both stimulus and the native DUT."""
    requested = request.config.getoption("toffee_ut_seed", default=int(os.environ.get("UCV_SEED", "1")))
    return int(os.environ.get("UCV_SEED", os.environ.get("TOFFEE_UT_SEED", "1")) if requested is None else requested)


@pytest.fixture(scope="function")
def rxsnp_native_dut(request, rxsnp_native_seed, toffee_register_dut, record_property):
    """Create, register, reset, and always finish one real native DUT."""
    from suites.cache.l2.dut.rxsnp import DUTRxsnpDut
    from suites.cache.l2.testbenches.rxsnp.env import reset_native_dut
    # Keep the native default dumpfile out of the suite root.
    request.getfixturevalue("monkeypatch").chdir(request.getfixturevalue("tmp_path"))
    dut = DUTRxsnpDut([f"+verilator+seed+{rxsnp_native_seed}"])
    try:
        record_property("toffee_ut_seed", rxsnp_native_seed)
        toffee_register_dut(dut)
        dut.InitClock("clock")
        reset_native_dut(dut)
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
def rxsnp_env(rxsnp_native_dut, request):
    """Enter one checked transaction session for a real native RXSNP DUT."""
    from suites.cache.l2.testbenches.rxsnp.env.agent import RxsnpEnv
    capture = request.node.get_closest_marker("selftest") is None
    return RxsnpEnv(rxsnp_native_dut, capture=capture)


@pytest.fixture
def rxsnp_env_with_observation_control(rxsnp_native_dut):
    """Route isolated observer faults through the same checked snapshot path."""
    from suites.cache.l2.testbenches.rxsnp.env.agent import RxsnpEnv
    def create(control=None, *, diagnostic=False):
        return RxsnpEnv(
            rxsnp_native_dut,
            capture=False,
            diagnostic=diagnostic,
            observation_control=control,
        )

    return create


@pytest.fixture
def rxsnp_diagnostic_env(rxsnp_native_dut):
    """Use isolated diagnostic coverage for structurally unproven samples."""
    from suites.cache.l2.testbenches.rxsnp.env.agent import RxsnpEnv
    return RxsnpEnv(rxsnp_native_dut, capture=False, diagnostic=True)
