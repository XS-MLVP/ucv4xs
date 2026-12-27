"""Transaction environment for IssueQueueAluBkuVset."""

from __future__ import annotations

from toffee import DriveStable, Execution, FallingEdge, XCommClockBackend

from suites.backend.int_region.testbenches.iq_alu_bku_vset.transactions import CycleObservation, IssueUop
from .bundle import build_bundles
from .driver import CycleRequest, IssueQueueDriver
from .monitor import IssueQueueMonitor


class IssueQueueEnv:
    """Own one backend/Execution and expose bounded transaction operations."""

    def __init__(self, dut):
        self.dut = dut
        self.inputs, self.outputs = build_bundles(dut)
        self.driver = IssueQueueDriver(dut, self.inputs)
        self.monitor = IssueQueueMonitor(dut, self.outputs)
        self.backend = None
        self.execution = None
        self._execution_cm = None
        self.history: list[CycleObservation] = []

    async def start(self) -> None:
        if self.execution is not None:
            return
        xclock = self.dut.GetXClock()
        if not xclock.HasClockPin(self.dut.clock):
            xclock.AddPin(self.dut.clock)
        self.backend = XCommClockBackend(xclock)
        self._execution_cm = Execution(self.backend)
        self.execution = await self._execution_cm.__aenter__()
        await self.monitor.start(self.execution)

    async def aclose(self) -> None:
        await self.monitor.aclose()
        if self._execution_cm is not None:
            cm, self._execution_cm = self._execution_cm, None
            self.execution = None
            await cm.__aexit__(None, None, None)
        if self.backend is not None:
            backend, self.backend = self.backend, None
            backend.close()

    async def cycle(self, request: CycleRequest | None = None, **kwargs) -> CycleObservation:
        """Drive all inputs on the falling edge and observe the next rising edge."""

        await self.start()
        request = request if request is not None else CycleRequest(**kwargs)
        await FallingEdge(self.dut.clock)
        self.driver.drive(request)
        await DriveStable(self.dut.clock)
        self.monitor.set_pre_edge_ready(self.dut.io_enq_0_ready.U())
        observation = await self.monitor.recv()
        self.history.append(observation)
        return observation

    async def reset(self, cycles: int = 3) -> list[CycleObservation]:
        """Apply reset for several clocks, then one release clock."""

        observations = []
        for _ in range(cycles):
            observations.append(await self.cycle(reset=1))
        observations.append(await self.cycle(reset=0))
        for _ in range(4):
            settle = await self.cycle()
            observations.append(settle)
            if settle.enq_ready:
                break
        else:
            raise TimeoutError("enq_ready did not recover within four cycles after reset")
        return observations

    async def idle_cycles(self, count: int = 1) -> list[CycleObservation]:
        return [await self.cycle() for _ in range(count)]

    async def offer(
        self,
        uop: IssueUop,
        *,
        slot: int = 0,
        timeout_cycles: int = 60,
        busy_table: int = 0,
        flush_valid: int = 0,
        flush_level: int = 0,
        flush_rob_flag: int = 0,
        flush_rob_value: int = 0,
        flush_rob_is_former: int = 0,
    ) -> CycleObservation:
        """Hold one transaction until the common ready accepts it."""

        if slot not in (0, 1):
            raise ValueError(f"slot must be 0 or 1, got {slot}")
        for _ in range(timeout_cycles):
            payload = {
                f"enq{slot}": uop,
                "busy_table": busy_table,
                "flush_valid": flush_valid,
                "flush_level": flush_level,
                "flush_rob_flag": flush_rob_flag,
                "flush_rob_value": flush_rob_value,
                "flush_rob_is_former": flush_rob_is_former,
            }
            observation = await self.cycle(**payload)
            if observation.pre_edge_ready and not flush_valid:
                return observation
        raise TimeoutError(
            f"enqueue slot {slot} was not accepted within {timeout_cycles} cycles"
        )

    async def offer_pair(
        self,
        uop0: IssueUop,
        uop1: IssueUop,
        *,
        timeout_cycles: int = 60,
        busy_table: int = 0,
        flush_valid: int = 0,
        flush_level: int = 0,
        flush_rob_flag: int = 0,
        flush_rob_value: int = 0,
        flush_rob_is_former: int = 0,
    ) -> CycleObservation:
        """Hold both enqueue channels until the shared ready accepts them."""

        for _ in range(timeout_cycles):
            observation = await self.cycle(
                enq0=uop0,
                enq1=uop1,
                busy_table=busy_table,
                flush_valid=flush_valid,
                flush_level=flush_level,
                flush_rob_flag=flush_rob_flag,
                flush_rob_value=flush_rob_value,
                flush_rob_is_former=flush_rob_is_former,
            )
            if observation.pre_edge_ready and not flush_valid:
                return observation
        raise TimeoutError(f"dual enqueue was not accepted within {timeout_cycles} cycles")

    async def wait_for_dequeues(
        self,
        count: int,
        *,
        timeout_cycles: int = 80,
        wakeup: bool = False,
        flush_rob: tuple[int, int, int] | None = None,
        cancel_mask: int = 0,
        ld_cancel_mask: int = 0,
    ) -> list[CycleObservation]:
        """Advance idle cycles until ``count`` dequeue valids are observed."""

        completions: list[CycleObservation] = []
        flush_valid = int(flush_rob is not None)
        flush_flag, flush_value, flush_former = flush_rob or (0, 0, 0)
        for _ in range(timeout_cycles):
            observation = await self.cycle(
                flush_valid=flush_valid,
                flush_rob_flag=flush_flag,
                flush_rob_value=flush_value,
                flush_rob_is_former=flush_former,
                og0_cancel_mask=cancel_mask,
                ld_cancel_mask=ld_cancel_mask,
                wb_wakeup_valid=int(wakeup),
            )
            if observation.deq_valid:
                completions.append(observation)
            if len(completions) >= count:
                return completions
        raise TimeoutError(
            f"observed {len(completions)} of {count} dequeues within {timeout_cycles} cycles"
        )

    async def wait_for_total_dequeues(
        self,
        *,
        start: int,
        total: int,
        timeout_cycles: int = 80,
    ) -> list[CycleObservation]:
        """Wait until the history since ``start`` contains ``total`` dequeues."""

        for _ in range(timeout_cycles):
            completions = self.previous_dequeues(start)
            if len(completions) >= total:
                return completions
            await self.cycle()
        completions = self.previous_dequeues(start)
        raise TimeoutError(
            f"observed {len(completions)} of {total} total dequeues within {timeout_cycles} cycles"
        )

    def previous_dequeues(self, start: int = 0) -> list[CycleObservation]:
        return [obs for obs in self.history[start:] if obs.deq_valid]

    def previous_wakeups(self, start: int = 0) -> list[CycleObservation]:
        return [obs for obs in self.history[start:] if obs.wakeup_valid]

    async def finish(
        self,
        *,
        observe_cycles: int = 2,
        allow_dequeue: bool = False,
        allow_wakeup: bool = False,
    ) -> list[CycleObservation]:
        """Observe a quiet tail without resetting or synthesizing responses."""

        observations = await self.idle_cycles(observe_cycles)
        unexpected_deq = [obs.cycle for obs in observations if obs.deq_valid and not allow_dequeue]
        unexpected_wakeup = [
            obs.cycle for obs in observations if obs.wakeup_valid and not allow_wakeup
        ]
        if unexpected_deq or unexpected_wakeup:
            raise AssertionError(
                "unexpected post-scenario activity: "
                f"deq_cycles={unexpected_deq}, wakeup_cycles={unexpected_wakeup}"
            )
        return observations
