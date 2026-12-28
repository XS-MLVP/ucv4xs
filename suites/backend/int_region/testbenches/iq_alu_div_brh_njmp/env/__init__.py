"""Transaction environment for IssueQueueAluDivBrhNjmp."""

from dataclasses import dataclass

from toffee import Execution, RisingEdge, XCommClockBackend

from suites.backend.int_region.testbenches.iq_alu_div_brh_njmp.coverage import CoverageRecorder
from suites.backend.int_region.testbenches.iq_alu_div_brh_njmp.transactions import Uop

from .bundle import IssueQueueBundles
from .driver import IssueQueueDriver
from .monitor import IssueQueueMonitor


@dataclass(frozen=True)
class OfferResult:
    """Result of holding one enqueue offer through its accepting edge."""

    accepted: bool
    physical_handshake: bool
    accepted_cycle: int
    before: object
    after: object


@dataclass(frozen=True)
class IssueObservation:
    """One observed dequeue event from a particular clock edge."""

    cycle: int
    port: int
    sample: object
    rob: int
    fu_type: int
    og1: object


class IssueQueueEnv:
    """Own the real DUT, clock execution, bundles, driver, and monitor."""

    def __init__(self, dut):
        self.dut = dut
        self.bundles = IssueQueueBundles.bind(dut)
        self.driver = IssueQueueDriver(self.bundles)
        self.monitor = IssueQueueMonitor(self.bundles)
        self.coverage = CoverageRecorder()
        self._backend = None
        self._execution = None
        self.cycle = 0

    async def __aenter__(self):
        self._backend = XCommClockBackend(self.dut)
        self._execution = Execution(self._backend)
        await self._execution.__aenter__()
        await self.reset()
        return self

    async def __aexit__(self, exc_type, exc, tb):
        try:
            if self._execution is not None:
                await self._execution.__aexit__(exc_type, exc, tb)
        finally:
            if self._backend is not None:
                self._backend.close()
            self._execution = None
            self._backend = None

    def _drive_idle(self):
        self.driver.clear_enq(0)
        self.driver.clear_enq(1)
        self.driver.idle_controls()

    async def reset(self, cycles=2):
        """Apply reset, release with idle inputs, and reset the local cycle count."""
        self._drive_idle()
        self.dut.reset.value = 1
        for _ in range(cycles):
            await RisingEdge(self.dut.clock)
        self.dut.reset.value = 0
        await RisingEdge(self.dut.clock)
        self.cycle = 0
        return self.monitor.capture()

    async def tick(self):
        """Advance exactly one rising edge and return the post-edge sample."""
        await RisingEdge(self.dut.clock)
        self.cycle += 1
        return self.monitor.capture()

    async def ticks(self, count):
        return [await self.tick() for _ in range(count)]

    async def offer(self, channel, uop: Uop, *, max_cycles=30, flush=False):
        """Hold a legal enqueue offer until accepted or the bounded wait expires."""
        if channel not in (0, 1):
            raise ValueError(f"invalid enqueue channel {channel}")
        if flush:
            self.driver.drive_flush()
        self.driver.drive_enq(channel, uop)
        for elapsed in range(1, max_cycles + 1):
            before = self.monitor.capture()
            physical = before.ready() and not flush
            after = await self.tick()
            if physical:
                self.driver.clear_enq(channel)
                if flush:
                    self.driver.clear_flush()
                return OfferResult(True, True, elapsed, before, after)
        self.driver.clear_enq(channel)
        if flush:
            self.driver.clear_flush()
        raise TimeoutError(f"enqueue channel {channel} not accepted in {max_cycles} cycles")

    async def offer_pair(self, uop_0: Uop, uop_1: Uop, *, max_cycles=30):
        """Offer one legal uop on each enqueue channel using their shared ready."""
        self.driver.drive_enq(0, uop_0)
        self.driver.drive_enq(1, uop_1)
        for elapsed in range(1, max_cycles + 1):
            before = self.monitor.capture()
            physical = before.ready()
            after = await self.tick()
            if physical:
                self.driver.clear_enq(0)
                self.driver.clear_enq(1)
                return OfferResult(True, True, elapsed, before, after)
        self.driver.clear_enq(0)
        self.driver.clear_enq(1)
        raise TimeoutError(f"dual enqueue not accepted in {max_cycles} cycles")

    async def offer_blocked_by_flush(
        self,
        channel,
        uop: Uop,
        *,
        level=0,
        rob=0,
        rob_flag=0,
        is_former=0,
    ):
        """Drive valid alongside flush for one edge and return the physical handshake."""
        self.driver.drive_enq(channel, uop)
        self.driver.drive_flush(
            level=level,
            rob=rob,
            rob_flag=rob_flag,
            is_former=is_former,
        )
        before = self.monitor.capture()
        after = await self.tick()
        self.driver.clear_enq(channel)
        self.driver.clear_flush()
        return OfferResult(False, before.ready(), 1, before, after)

    def observe_current(self):
        """Capture the current cycle without advancing time."""
        return self.monitor.capture()

    def issue_at(self, port, sample):
        """Return an IssueObservation if the selected output port is valid."""
        if not sample.deq_valid(port):
            return None
        og1 = sample.og1_0 if port == 0 else sample.og1_1
        return IssueObservation(
            cycle=self.cycle,
            port=port,
            sample=sample,
            rob=sample.deq(port, "robIdx_value"),
            fu_type=sample.deq(port, "fuType"),
            og1=og1,
        )

    async def wait_for_issue(self, ports=(0, 1), timeout_cycles=30):
        """Return the first real issue on any requested port within a bound."""
        for _ in range(timeout_cycles):
            sample = self.observe_current()
            found = [self.issue_at(port, sample) for port in ports]
            found = [item for item in found if item is not None]
            if found:
                return found
            await self.tick()
        raise TimeoutError(f"no issue on ports {ports} in {timeout_cycles} cycles")

    async def wait_for_specific_issue(
        self, rob, ports=(0, 1), timeout_cycles=30, fail_on_other=True
    ):
        """Wait for one specific accepted identity on the requested ports."""
        seen = []
        for _ in range(timeout_cycles):
            sample = self.observe_current()
            current = [
                item
                for item in (self.issue_at(port, sample) for port in ports)
                if item is not None
            ]
            seen.extend(current)
            for item in current:
                if item.rob == rob:
                    return item, seen
            if current and fail_on_other:
                raise AssertionError(
                    f"expected ROB {rob}, observed {[item.rob for item in current]}"
                )
            await self.tick()
        raise TimeoutError(f"ROB {rob} not issued in {timeout_cycles} cycles; seen={seen}")

    async def pulse_responses(self, **values):
        """Drive response pins for one rising edge, then return to idle."""
        self.driver.drive_responses(**values)
        sample = await self.tick()
        self.driver.clear_responses()
        return sample

    async def pulse_flush(self, *, level=0, rob=0, rob_flag=0, is_former=0):
        self.driver.drive_flush(
            level=level,
            rob=rob,
            rob_flag=rob_flag,
            is_former=is_former,
        )
        sample = await self.tick()
        self.driver.clear_flush()
        return sample

    async def pulse_wb_wakeup(self, pdest, rf_wen=1):
        self.driver.drive_wb_wakeup(pdest, rf_wen=rf_wen)
        sample = await self.tick()
        self.driver.clear_wb_wakeup()
        return sample

    async def pulse_wb_wakeup_delayed(self, pdest, rf_wen=1):
        self.driver.drive_wb_wakeup_delayed(pdest, rf_wen=rf_wen)
        sample = await self.tick()
        self.driver.clear_wb_wakeup_delayed()
        return sample

    async def pulse_exu_wakeup(self, pdest, rf_wen=1):
        """Drive one external execution-unit wakeup for one rising edge."""
        self.driver.drive_exu_wakeup(pdest, rf_wen=rf_wen)
        sample = await self.tick()
        self.driver.clear_exu_wakeup()
        return sample

    async def pulse_iq_wakeup(
        self,
        source,
        pdest,
        *,
        rf_wen=1,
        rc_dest=0,
        load_dependencies=(0, 0, 0),
        is0_lat=0,
    ):
        self.driver.drive_iq_wakeup(
            source,
            pdest,
            rf_wen=rf_wen,
            rc_dest=rc_dest,
            load_dependencies=load_dependencies,
            is0_lat=is0_lat,
        )
        sample = await self.tick()
        self.driver.clear_iq_wakeups()
        return sample

    async def pulse_iq_wakeup_delayed(
        self,
        source,
        pdest,
        *,
        rf_wen=1,
        rc_dest=0,
        load_dependencies=(0, 0, 0),
        is0_lat=0,
    ):
        self.driver.drive_iq_wakeup_delayed(
            source,
            pdest,
            rf_wen=rf_wen,
            rc_dest=rc_dest,
            load_dependencies=load_dependencies,
            is0_lat=is0_lat,
        )
        sample = await self.tick()
        self.driver.clear_iq_delayed_wakeups()
        return sample

    def set_replace_rc_idx(self, value):
        """Drive the public replaceRCIdx_0 input without consuming a cycle."""
        self.driver.drive_replace_rc_idx(value)

    async def pulse_iq_wakeup_with_cancel(
        self,
        source,
        pdest,
        cancel_exu,
        *,
        rf_wen=1,
        rc_dest=0,
        load_dependencies=(0, 0, 0),
        is0_lat=1,
    ):
        """Drive an IQ wakeup and its optional og0 cancel on the same edge."""
        self.driver.drive_iq_wakeup(
            source,
            pdest,
            rf_wen=rf_wen,
            rc_dest=rc_dest,
            load_dependencies=load_dependencies,
            is0_lat=is0_lat,
        )
        self.driver.drive_og0_cancel(cancel_exu)
        sample = await self.tick()
        self.driver.clear_iq_wakeups()
        self.driver.clear_cancels()
        return sample

    async def send(self, uop: Uop, *, channel=None, max_cycles=30):
        """Public request API: enqueue on a supplied or contract-selected channel."""
        if channel is None:
            from suites.backend.int_region.testbenches.iq_alu_div_brh_njmp.model import expected_port

            channel = expected_port(uop.fu_type)
        return await self.offer(channel, uop, max_cycles=max_cycles)

    async def receive(self, rob, *, ports=(0, 1), timeout_cycles=30):
        """Public response API: wait for and return one specific issued identity."""
        observation, _ = await self.wait_for_specific_issue(
            rob,
            ports=ports,
            timeout_cycles=timeout_cycles,
        )
        return observation

    async def finish(self, observe_cycles=2):
        """Observe the legal autonomous tail without resetting or injecting debt."""
        return await self.ticks(observe_cycles)

    async def pulse_og0_cancel(self, exu):
        self.driver.drive_og0_cancel(exu)
        sample = await self.tick()
        self.driver.clear_cancels()
        return sample

    async def pulse_load_cancel(self, lane):
        self.driver.drive_load_cancel(lane)
        sample = await self.tick()
        self.driver.clear_cancels()
        return sample


__all__ = [
    "IssueObservation",
    "IssueQueueBundles",
    "IssueQueueEnv",
    "OfferResult",
]
