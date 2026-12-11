"""Register the Queue DUT and the independent model fixtures."""

import os

import pytest


@pytest.fixture
def queue_seed(pytestconfig):
    """Use the runner's requested seed for both Python and native stimulus."""
    requested = pytestconfig.getoption("toffee_ut_seed", default=None)
    if requested is not None:
        return int(requested)
    return int(os.environ.get("UCV_SEED", os.environ.get("TOFFEE_SEED", "1")))


@pytest.fixture
def queue_native_dut(toffee_register_dut, record_property, queue_seed, request, tmp_path):
    """Yield a freshly reset Queue with idle handshake inputs."""
    from suites.cache.l2.dut.queue import DUTQueueDut

    # Verilator reserves argv[0] for the executable name.
    seed_argument = f"+verilator+seed+{queue_seed}"
    dut = DUTQueueDut(
        ["queue", seed_argument],
        waveform_filename=str(tmp_path / "queue.fst"),
        coverage_filename=str(tmp_path / "queue.dat"),
    )
    try:
        record_property("toffee_ut_seed", queue_seed)
        record_property("queue_native_seed_argument", seed_argument)
        toffee_register_dut(dut)
        idle_before_reset = getattr(request, "param", False)
        if idle_before_reset:
            # The Queue contract starts at the explicit reset below.
            idle_inputs = (dut.reset, dut.io_enq_valid, dut.io_deq_ready)
            for signal in idle_inputs:
                signal.ImmSet(0)
            assert tuple(int(signal.value) for signal in idle_inputs) == (0, 0, 0)
        dut.InitClock("clock")
        dut.io_enq_valid.value = 0
        dut.io_deq_ready.value = 0
        if idle_before_reset:
            dut.RefreshComb()
        dut.reset.value = 1
        dut.Step(2)
        dut.reset.value = 0
        dut.Step()
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
def queue_env(queue_native_dut, request):
    """Create a transaction environment for the same registered Queue DUT."""
    from suites.cache.l2.testbenches.queue.env import QueueEnv

    capture = request.node.get_closest_marker("selftest") is None
    return QueueEnv(queue_native_dut, capture=capture)


@pytest.fixture
def queue_oracle():
    """Give each model self-check its own FIFO and unbound comparison ledger."""
    from suites.cache.l2.testbenches.queue.checker import QueueChecker
    from suites.cache.l2.testbenches.queue.model import QueueModel

    model = QueueModel()
    try:
        yield model, QueueChecker()
    finally:
        # Discard any pending input history even if a self-check aborts.
        model.set_reset(True)
