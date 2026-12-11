"""Exercise Queue Bundle validation and ownership on the registered native DUT."""

import pytest

from suites.cache.l2.testbenches.queue.env import QueueBundle


pytestmark = [pytest.mark.selftest, pytest.mark.envcheck]


class PortOverride:
    """Present a single malformed export while reusing the other real ports."""

    def __init__(self, dut, name, replacement):
        self.dut = dut
        self.name = name
        self.replacement = replacement

    def __getattr__(self, name):
        if name == self.name:
            return self.replacement
        return getattr(self.dut, name)


def test_native_queue_bundle(queue_native_dut):
    bundle = QueueBundle(queue_native_dut)
    assert bundle.read("reset") == 0
    assert bundle.read("io_deq_valid") == 0

    for name, replacement, message in (
        ("io_deq_bits_vaddr", None, "missing Queue export port io_deq_bits_vaddr"),
        ("io_deq_bits_vaddr", queue_native_dut.io_deq_bits_tag, "width 44"),
        ("io_deq_bits_tag", queue_native_dut.io_enq_bits_tag, "IsOutIO"),
        ("io_enq_valid", queue_native_dut.reset, "aliases reset"),
    ):
        with pytest.raises(ValueError, match=message):
            QueueBundle(PortOverride(queue_native_dut, name, replacement))

    lease = bundle.claim()
    try:
        with pytest.raises(RuntimeError, match="already claimed"):
            QueueBundle(queue_native_dut).claim()
        with pytest.raises(ValueError, match="cannot write clock"):
            lease.drive({"clock": 1})
        with pytest.raises(ValueError, match="cannot write io_deq_valid"):
            lease.drive({"io_deq_valid": 1})
        with pytest.raises(ValueError, match="out of range for io_deq_ready"):
            lease.drive({"io_deq_ready": 2})
        lease.drive({"io_deq_ready": 1})
        assert bundle.read("io_deq_ready") == 1
        lease.drive({"io_deq_ready": 0})
    finally:
        lease.close()

    with pytest.raises(RuntimeError, match="claim is inactive"):
        lease.drive({"io_deq_ready": 1})
    QueueBundle(queue_native_dut).claim().close()
