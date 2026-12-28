"""IssueQueueLdu transaction environment over the real compiled Picker DUT."""

from contextlib import asynccontextmanager
from typing import AsyncIterator

from toffee import ClockCycles, Execution, FallingEdge, RisingEdge, XCommClockBackend

from suites.backend.int_region.testbenches.iq_ldu.coverage import DEFAULT_COVERAGE
from suites.backend.int_region.testbenches.iq_ldu.model import QueueOracle
from suites.backend.int_region.testbenches.iq_ldu.transactions import OutputSnapshot, Uop

from .bundle import IssueQueueLduBundles, bind_issuequeueldu_bundles
from .driver import IssueQueueLduDriver
from .monitor import OutputMonitor


class IssueQueueLduEnv:
    """Own the explicit port bundles, driver, monitor, oracle and backend."""

    def __init__(self, dut) -> None:
        self.dut = dut
        self.bundles: IssueQueueLduBundles = bind_issuequeueldu_bundles(dut)
        self.driver = IssueQueueLduDriver(self.bundles)
        self.monitor = OutputMonitor(self.bundles.outputs)
        self.oracle = QueueOracle()
        self.coverage = DEFAULT_COVERAGE
        self.xclock = dut.GetXClock()
        self.xclock.AddPin(dut.clock)
        self.clock = dut.clock
        self.backend = XCommClockBackend(self.xclock)
        self._execution = None

    @asynccontextmanager
    async def execution(self) -> AsyncIterator["IssueQueueLduEnv"]:
        """Enter the one simulation owner for this environment."""
        if self._execution is not None:
            yield self
            return
        async with Execution(
            self.backend, default_sample=RisingEdge(self.clock)
        ) as execution:
            self._execution = execution
            try:
                yield self
            finally:
                self._execution = None

    def close(self) -> None:
        """Release the native clock backend; DUT Finish is owned by conftest."""
        self.backend.close()

    def _require_execution(self) -> None:
        if self._execution is None:
            raise RuntimeError("use `async with env.execution()` before advancing the DUT")

    def sample(self) -> OutputSnapshot:
        return self.monitor.capture()

    async def step(self, cycles: int = 1) -> None:
        self._require_execution()
        await ClockCycles(self.clock, cycles)

    async def reset(self, cycles: int = 3) -> None:
        """Apply an explicit high reset and return to a quiet queue state."""
        self._require_execution()
        self.driver.drive_idle()
        self.dut.reset.Set(1)
        await ClockCycles(self.clock, cycles)
        self.dut.reset.Set(0)
        await ClockCycles(self.clock, 4)
        self.oracle.clear()

    async def offer(self, port: int, uop: Uop, max_cycles: int = 24) -> OutputSnapshot:
        """Hold one enqueue request until the shared ready is sampled high."""
        self._require_execution()
        if port not in (0, 1):
            raise ValueError(f"invalid enqueue port: {port}")
        uop.validate()
        await FallingEdge(self.clock)
        self.driver.set_enq(port, uop)
        for _ in range(max_cycles):
            await RisingEdge(self.clock)
            snapshot = self.sample()
            if snapshot.enq_ready:
                self.driver.set_enq(port, None)
                self.oracle.accept(uop)
                return snapshot
        self.driver.set_enq(port, None)
        raise TimeoutError(f"enq_{port} was not accepted within {max_cycles} cycles")

    async def offer_dual(
        self, uop0: Uop, uop1: Uop, max_cycles: int = 24
    ) -> OutputSnapshot:
        """Hold both enqueue ports until their shared ready is sampled high."""
        self._require_execution()
        uop0.validate()
        uop1.validate()
        await FallingEdge(self.clock)
        self.driver.set_enq(0, uop0)
        self.driver.set_enq(1, uop1)
        for _ in range(max_cycles):
            await RisingEdge(self.clock)
            snapshot = self.sample()
            if snapshot.enq_ready:
                self.driver.set_enq(0, None)
                self.driver.set_enq(1, None)
                self.oracle.accept(uop0)
                self.oracle.accept(uop1)
                return snapshot
        self.driver.set_enq(0, None)
        self.driver.set_enq(1, None)
        raise TimeoutError(f"dual enqueue was not accepted within {max_cycles} cycles")

    async def wake_source(
        self,
        pdest: int,
        *,
        rf_wen: int = 1,
        rc_dest: int = 0,
    ) -> OutputSnapshot:
        """Pulse wakeupFromIQ_0 for one rising edge."""
        self._require_execution()
        await FallingEdge(self.clock)
        self.driver.drive_wakeup(
            iq0_rfWen=rf_wen,
            iq0_pdest=pdest,
            iq0_rcDest=rc_dest,
        )
        await RisingEdge(self.clock)
        snapshot = self.sample()
        self.driver.drive_wakeup()
        return snapshot

    async def wake_source_delayed(
        self,
        pdest: int,
        *,
        rf_wen: int = 1,
        rc_dest: int = 0,
    ) -> OutputSnapshot:
        """Pulse wakeupFromIQDelayed_0 for one rising edge."""
        self._require_execution()
        await FallingEdge(self.clock)
        self.driver.drive_wakeup(
            iqd0_rfWen=rf_wen,
            iqd0_pdest=pdest,
            iqd0_rcDest=rc_dest,
        )
        await RisingEdge(self.clock)
        snapshot = self.sample()
        self.driver.drive_wakeup()
        return snapshot

    async def pulse_all_wakeup_pattern(self, pattern: int) -> OutputSnapshot:
        """Drive every legal wakeup input at one full-width toggle level."""
        self._require_execution()
        await FallingEdge(self.clock)
        self.driver.drive_wakeup_all(pattern)
        await RisingEdge(self.clock)
        snapshot = self.sample()
        self.driver.drive_wakeup_all(0)
        return snapshot

    async def drive_mem_wakeup(
        self,
        *,
        valid: int,
        rf_wen: int = 0,
        fp_wen: int = 0,
        pdest: int = 0,
        rc_dest: int = 0,
    ) -> OutputSnapshot:
        """Drive one memIO load wakeup cycle and sample the registered output."""
        self._require_execution()
        await FallingEdge(self.clock)
        self.driver.drive_cancel(replace_rc_idx=rc_dest)
        self.driver.drive_mem_wakeup(
            valid=valid,
            rf_wen=rf_wen,
            fp_wen=fp_wen,
            pdest=pdest,
        )
        await RisingEdge(self.clock)
        # The generated top registers the wakeup output; hold the input for the
        # following edge so the stable output sample is the registered result.
        await RisingEdge(self.clock)
        snapshot = self.sample()
        self.driver.drive_mem_wakeup()
        return snapshot

    async def pulse_response(
        self,
        *,
        og0_failed: int = 0,
        og0_fuType: int = 0,
        og1_failed: int = 0,
        og1_fuType: int = 0,
        sn_finalSuccess: int = 0,
        sn_lqIdx_flag: int = 0,
        sn_lqIdx_value: int = 0,
    ) -> OutputSnapshot:
        """Drive one response cycle and return its rising-edge output snapshot."""
        self._require_execution()
        await FallingEdge(self.clock)
        self.driver.drive_responses(
            og0_failed=og0_failed,
            og0_fuType=og0_fuType,
            og1_failed=og1_failed,
            og1_fuType=og1_fuType,
            sn_finalSuccess=sn_finalSuccess,
            sn_lqIdx_flag=sn_lqIdx_flag,
            sn_lqIdx_value=sn_lqIdx_value,
        )
        await RisingEdge(self.clock)
        snapshot = self.sample()
        self.driver.drive_responses()
        return snapshot

    async def pulse_flush(
        self,
        *,
        level: int = 0,
        rob_flag: int = 0,
        rob_value: int = 0,
        rob_is_former: int = 0,
    ) -> OutputSnapshot:
        """Drive one flush cycle and return its rising-edge snapshot."""
        self._require_execution()
        await FallingEdge(self.clock)
        self.driver.drive_flush(
            valid=1,
            level=level,
            rob_flag=rob_flag,
            rob_value=rob_value,
            rob_is_former=rob_is_former,
        )
        await RisingEdge(self.clock)
        snapshot = self.sample()
        self.driver.drive_flush()
        return snapshot

    async def pulse_cancel(
        self,
        *,
        og0: tuple[int, int, int, int, int, int] = (0, 0, 0, 0, 0, 0),
        ld: tuple[int, int, int] = (0, 0, 0),
    ) -> OutputSnapshot:
        """Drive one cancel cycle and return its rising-edge snapshot."""
        self._require_execution()
        await FallingEdge(self.clock)
        self.driver.drive_cancel(og0=og0, ld=ld)
        await RisingEdge(self.clock)
        snapshot = self.sample()
        self.driver.drive_cancel()
        return snapshot

    async def wait_deq(
        self, timeout_cycles: int = 32
    ) -> OutputSnapshot:
        """Return the first valid dequeue snapshot, without matching expected."""
        self._require_execution()
        for _ in range(timeout_cycles):
            await RisingEdge(self.clock)
            snapshot = self.sample()
            if snapshot.deq_valid:
                return snapshot
        raise TimeoutError(f"no deqDelay_0.valid within {timeout_cycles} cycles")

    async def observe(self, cycles: int = 1) -> list[OutputSnapshot]:
        self._require_execution()
        result: list[OutputSnapshot] = []
        for _ in range(cycles):
            await RisingEdge(self.clock)
            result.append(self.sample())
        return result

    async def send(self, uop: Uop, port: int = 0, max_cycles: int = 24) -> OutputSnapshot:
        """Submit one validated uop and return the acceptance snapshot."""
        return await self.offer(port, uop, max_cycles=max_cycles)

    async def send_dual(
        self, uop0: Uop, uop1: Uop, max_cycles: int = 24
    ) -> OutputSnapshot:
        """Submit two validated uops on the shared-ready ports."""
        return await self.offer_dual(uop0, uop1, max_cycles=max_cycles)

    async def receive_deq(self, timeout_cycles: int = 32) -> OutputSnapshot:
        """Wait for the first valid dequeue response without peeking at expected."""
        return await self.wait_deq(timeout_cycles=timeout_cycles)

    async def receive_wakeup(self, timeout_cycles: int = 8) -> OutputSnapshot:
        """Wait for the first valid wakeupToIQ_0 output."""
        self._require_execution()
        for _ in range(timeout_cycles):
            await RisingEdge(self.clock)
            snapshot = self.sample()
            if snapshot.wakeup_valid:
                return snapshot
        raise TimeoutError(f"no wakeupToIQ_0.valid within {timeout_cycles} cycles")

    async def finish(self, timeout_cycles: int = 32, observe_cycles: int = 0) -> None:
        """Check all accepted obligations are settled; never reset or clear debt."""
        self._require_execution()
        if self.oracle.outstanding:
            raise AssertionError(
                f"{self.oracle.outstanding} accepted IssueQueueLdu transactions remain unsettled"
            )
        if observe_cycles:
            for snapshot in await self.observe(observe_cycles):
                if snapshot.deq_valid:
                    raise AssertionError(
                        "unexpected deqDelay_0.valid after all accepted transactions settled"
                    )


__all__ = [
    "IssueQueueLduEnv",
    "IssueQueueLduBundles",
    "bind_issuequeueldu_bundles",
]
