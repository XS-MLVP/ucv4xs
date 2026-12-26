"""Response monitor for PtwCache."""

from toffee import ReadyValid, ReadyValidMonitor

from suites.memblock.mmu.testbenches.ptwcache.transactions import Response


class PtwCacheMonitor:
    """Observe response handshakes through a Toffee ReadyValidMonitor."""

    def __init__(self, env):
        self.env = env
        self.resp_if = ReadyValid(
            clock=env.dut.clock,
            valid=env.dut.io_resp_valid,
            ready=env.dut.io_resp_ready,
            bits=env.resp_bits,
            role="monitor",
            name="ptwcache-resp",
        )
        self.resp_monitor = ReadyValidMonitor(
            self.resp_if,
            decoder=lambda value: Response.from_snapshot(value),
            capacity=256,
        )

    def cycle_snapshot(self):
        return self.env.outputs["resp"].sample()
