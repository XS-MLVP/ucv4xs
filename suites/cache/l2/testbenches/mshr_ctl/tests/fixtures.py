"""Register the native MSHRCtl and logical transaction fixtures."""

import os

import pytest
import pytest_asyncio


def pytest_configure(config):
    config.addinivalue_line("markers", "modelcheck: independent reference-model self-check")


@pytest.fixture
def mshr_ctl_quiet_model():
    """Give one test its own empty-history oracle, with no native resources."""
    from suites.cache.l2.testbenches.mshr_ctl.model import QuietModel

    return QuietModel()


@pytest.fixture
def mshr_ctl_native_seed(request):
    """Use the runner's request for the constructor and local generators."""
    requested = request.config.getoption("toffee_ut_seed", default=int(os.environ.get("UCV_SEED", "1")))
    if requested is None:
        requested = os.environ.get("UCAGENT_UT_SEED", os.environ.get("TOFFEE_UT_SEED", "1"))
    return int(requested)


@pytest.fixture
def mshr_ctl_registered_native(toffee_register_dut, mshr_ctl_native_seed, record_property):
    """Construct, register and release one native DUT before any clock advances."""
    from suites.cache.l2.dut.mshr_ctl import DUTMshrCtlDut

    argv = ["mshr_ctl", f"+verilator+seed+{mshr_ctl_native_seed}"]
    dut = DUTMshrCtlDut(argv)
    try:
        record_property("toffee_ut_seed", mshr_ctl_native_seed)
        print(f"Native argv: {argv!r}")
        toffee_register_dut(dut)
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
def mshr_ctl_native_session(mshr_ctl_registered_native):
    """Preserve the existing reset and Q history for transaction fixtures."""
    from suites.cache.l2.testbenches.mshr_ctl.env import initialize_native_dut

    return mshr_ctl_registered_native, initialize_native_dut(mshr_ctl_registered_native)


@pytest.fixture
def mshr_ctl_clean_probe(mshr_ctl_registered_native):
    """Give the logical replay agent a registered DUT before any reset edges."""
    from suites.cache.l2.testbenches.mshr_ctl.env.replay import CleanProbeAgent

    return CleanProbeAgent(mshr_ctl_registered_native)


@pytest.fixture
def mshr_ctl_native_dut(mshr_ctl_native_session):
    """Expose the registered native DUT to framework fixture consumers."""
    dut, _ = mshr_ctl_native_session
    return dut


@pytest_asyncio.fixture
async def mshr_ctl_env(mshr_ctl_native_dut, mshr_ctl_native_session, request):
    """Give scenarios one logical agent over the registered native session."""
    from suites.cache.l2.testbenches.mshr_ctl.env.agent import MSHRCtlAgent

    _, bundle = mshr_ctl_native_session
    capture = request.node.get_closest_marker("selftest") is None
    async with MSHRCtlAgent(mshr_ctl_native_dut, bundle, capture=capture) as agent:
        yield agent


@pytest.fixture
def mshr_ctl_capacity_replay(mshr_ctl_registered_native):
    """Use a registered native session for the bounded capacity histories."""
    from suites.cache.l2.testbenches.mshr_ctl.env.replay import CapacityAgent

    return CapacityAgent(mshr_ctl_registered_native)


@pytest.fixture
def mshr_ctl_sourceb_burst(mshr_ctl_registered_native):
    """Replay fixed SourceB history from reset on the registered session."""
    from suites.cache.l2.testbenches.mshr_ctl.env.replay import SourceBBurstAgent

    return SourceBBurstAgent(mshr_ctl_registered_native)


@pytest.fixture
def mshr_ctl_pending_probe_replay(mshr_ctl_registered_native):
    """Use the real, already registered DUT for the held/open contrast."""
    from suites.cache.l2.testbenches.mshr_ctl.env.replay import PendingProbeAgent

    return PendingProbeAgent(mshr_ctl_registered_native)
