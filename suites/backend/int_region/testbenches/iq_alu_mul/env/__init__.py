"""IssueQueueAluMul verification environment."""

from dataclasses import dataclass

from toffee import Execution, XCommClockBackend

from suites.backend.int_region.testbenches.iq_alu_mul.coverage import FormalCoverage
from suites.backend.int_region.testbenches.iq_alu_mul.env.bundle import bind_inputs, bind_outputs
from suites.backend.int_region.testbenches.iq_alu_mul.env.driver import IssueQueueDriver
from suites.backend.int_region.testbenches.iq_alu_mul.env.monitor import IssueQueueMonitor
from suites.backend.int_region.testbenches.iq_alu_mul.model import IssueQueueModel
from suites.backend.int_region.testbenches.iq_alu_mul.transactions import IssueRequest, IssueResponse, StepObservation


@dataclass(frozen=True)
class WakeupObservation:
    cycle: int
    rf_wen: int
    pdest: int
    load_dependency_0: int
    load_dependency_1: int
    load_dependency_2: int
    is0_lat: int
    rc_dest: int


class IssueQueueAluMulEnv:
    """Own the real DUT execution context and transaction-level API."""

    def __init__(self, dut):
        self.dut = dut
        self.inputs = bind_inputs(dut)
        self.outputs = bind_outputs(dut)
        self.driver = IssueQueueDriver(dut, self.inputs)
        self.monitor = IssueQueueMonitor(dut, self.outputs)
        self.model = IssueQueueModel()
        self.coverage = FormalCoverage()
        self.backend = None
        self.execution = None
        self.cycle = 0
        self.responses: list[IssueResponse] = []
        self.wakeups: list[WakeupObservation] = []
        self.busy_table_history: list[tuple[int, int]] = []
        self.last_issued_uid: int | None = None

    async def __aenter__(self):
        self.dut.InitClock("clock")
        self.backend = XCommClockBackend(self.dut.GetXClock())
        self.execution = Execution(self.backend)
        await self.execution.__aenter__()
        return self

    async def __aexit__(self, exc_type, exc, tb):
        try:
            if self.execution is not None:
                await self.execution.__aexit__(exc_type, exc, tb)
        finally:
            if self.backend is not None:
                self.backend.close()
                self.backend = None
            self.execution = None

    def _clear_ledger(self) -> None:
        self.model = IssueQueueModel()
        self.responses.clear()
        self.wakeups.clear()
        self.busy_table_history.clear()
        self.last_issued_uid = None
        self.cycle = 0

    def _match_uid(self, snapshot: dict[str, int]) -> int | None:
        candidates = []
        for uid, entry in self.model.entries.items():
            req = entry.request
            if entry.cancelled:
                continue
            if (
                req.effective_rob_value == snapshot["deq_robIdx_value"]
                and req.effective_pdest == snapshot["deq_pdest"]
                and req.fu_type == snapshot["deq_fuType"]
            ):
                candidates.append(uid)
        if len(candidates) == 1:
            return candidates[0]
        return candidates[0] if candidates else None

    def _capture_post(self, cycle: int, snapshot: dict[str, int]) -> None:
        self.busy_table_history.append((cycle, snapshot["busyTableWrite"]))
        if snapshot["deq_valid"]:
            uid = self._match_uid(snapshot)
            response = IssueResponse.from_snapshot(cycle, snapshot, uid=uid)
            self.responses.append(response)
            self.last_issued_uid = uid
            if uid is not None:
                self.model.mark_issued(uid)
        if snapshot["wakeup_valid"]:
            self.wakeups.append(
                WakeupObservation(
                    cycle=cycle,
                    rf_wen=snapshot["wakeup_rfWen"],
                    pdest=snapshot["wakeup_pdest"],
                    load_dependency_0=snapshot["wakeup_loadDependency_0"],
                    load_dependency_1=snapshot["wakeup_loadDependency_1"],
                    load_dependency_2=snapshot["wakeup_loadDependency_2"],
                    is0_lat=snapshot["wakeup_is0Lat"],
                    rc_dest=snapshot["wakeup_rcDest"],
                )
            )

    async def reset(self) -> dict[str, int]:
        """Apply reset, release it, and leave the queue idle with known outputs."""
        self._clear_ledger()
        self.driver.idle(reset=1)
        await self.driver.apply()
        await self.monitor.wait_rising()
        await self.driver.apply()
        await self.monitor.wait_rising()

        self.driver.idle(reset=0)
        await self.driver.apply()
        await self.monitor.wait_rising()
        await self.driver.apply()
        await self.monitor.wait_rising()
        return self.monitor.sample()

    async def step(self) -> StepObservation:
        """Commit the driver's prepared inputs and capture pre/post-edge outputs."""
        await self.driver.apply()
        actual_inputs = {
            name: value.as_int(strict=True)
            for name, value in self.inputs.sample().items()
        }
        pre = self.monitor.sample()
        await self.monitor.wait_rising()
        post = self.monitor.sample()
        observation = StepObservation(
            cycle=self.cycle,
            pre=pre,
            post=post,
            inputs=actual_inputs,
        )
        self._capture_post(self.cycle, post)
        self.cycle += 1
        return observation

    async def idle_cycle(self, *, busy_table_read: int = 0) -> StepObservation:
        self.driver.idle()
        if busy_table_read:
            self.driver.set_busy_table_read(busy_table_read)
        return await self.step()

    async def offer_once(
        self,
        port: int,
        request: IssueRequest,
        *,
        busy_table_read: int = 0,
    ) -> StepObservation:
        """Offer one request for exactly one cycle and report real acceptance."""
        self.driver.idle()
        if busy_table_read:
            self.driver.set_busy_table_read(busy_table_read)
        self.driver.set_enq(port, request)
        observation = await self.step()
        if observation.accepted_on(port):
            self.model.accept(request, observation.cycle)
        return observation

    async def offer_with_flush(
        self,
        port: int,
        request: IssueRequest,
        *,
        rob_value: int,
        flag: int = 0,
        level: int = 0,
        is_former: int = 0,
    ) -> StepObservation:
        """Offer one request in the same cycle as an asserted flush control."""
        self.driver.idle()
        self.driver.set_flush(
            rob_value=rob_value,
            flag=flag,
            level=level,
            is_former=is_former,
            valid=1,
        )
        self.driver.set_enq(port, request)
        return await self.step()

    async def offer(
        self,
        port: int,
        request: IssueRequest,
        timeout_cycles: int = 20,
        *,
        busy_table_read: int = 0,
    ) -> StepObservation:
        """Hold a request until the real ready/valid handshake accepts it."""
        for _ in range(timeout_cycles):
            self.driver.idle()
            if busy_table_read:
                self.driver.set_busy_table_read(busy_table_read)
            self.driver.set_enq(port, request)
            observation = await self.step()
            if observation.accepted_on(port):
                self.model.accept(request, observation.cycle)
                return observation
        raise TimeoutError(
            f"request uid={request.uid} was not accepted on port {port} "
            f"within {timeout_cycles} cycles"
        )

    async def run_idle(
        self, cycles: int, *, busy_table_read: int = 0
    ) -> list[StepObservation]:
        return [
            await self.idle_cycle(busy_table_read=busy_table_read)
            for _ in range(cycles)
        ]

    def cancel_tracking(self, uids) -> None:
        """Cancel the independent transaction ledger for selected accepted UIDs."""
        self.model.cancel(uids)

    def observe_ready(self) -> int:
        """Sample the current shared enqueue-ready value without advancing time."""
        return self.monitor.sample()["enqReady"]

    def observe_busy_table_write(self) -> int:
        """Sample the current busy-table write strobe without advancing time."""
        return self.monitor.sample()["busyTableWrite"]

    async def receive(
        self, *, start_index: int | None = None, timeout_cycles: int = 20
    ) -> IssueResponse:
        """Return the first real dequeue response at or after start_index."""
        start = len(self.responses) if start_index is None else start_index
        for _ in range(timeout_cycles + 1):
            if len(self.responses) > start:
                return self.responses[start]
            await self.idle_cycle()
        raise TimeoutError(
            f"no dequeue response observed within {timeout_cycles} cycles"
        )

    async def submit_and_receive(
        self, port: int, request: IssueRequest, *, timeout_cycles: int = 20
    ) -> tuple[StepObservation, IssueResponse]:
        """Accept one request, then return the first subsequent dequeue response."""
        response_index = len(self.responses)
        accepted = await self.offer(port, request, timeout_cycles=timeout_cycles)
        response = await self.receive(
            start_index=response_index, timeout_cycles=timeout_cycles
        )
        return accepted, response

    async def finish(
        self,
        *,
        observe_cycles: int = 2,
        expected_outstanding: set[int] | None = None,
    ) -> dict:
        """Observe the tail without clearing debts and check transaction conservation."""
        response_start = len(self.responses)
        await self.run_idle(observe_cycles)
        expected = set() if expected_outstanding is None else set(expected_outstanding)
        actual = set(self.model.outstanding())
        if actual != expected:
            raise AssertionError(
                f"outstanding UID mismatch: expected={sorted(expected)} "
                f"actual={sorted(actual)}"
            )
        return {
            "responses_during_tail": self.responses[response_start:],
            "outstanding": sorted(actual),
        }

    async def wakeup_wb(
        self,
        *,
        pdest: int,
        rf_wen: int = 1,
        valid: int = 1,
        cancelled: bool = False,
        busy_table_read: int = 0,
    ) -> StepObservation:
        self.driver.idle()
        if busy_table_read:
            self.driver.set_busy_table_read(busy_table_read)
        self.driver.set_wakeup_wb(pdest=pdest, rf_wen=rf_wen, valid=valid)
        observation = await self.step()
        if valid and not cancelled:
            self.model.apply_wakeup(pdest, rf_wen)
        return observation

    async def wakeup_wb_delayed(
        self,
        *,
        pdest: int,
        rf_wen: int = 1,
        valid: int = 1,
        cancelled: bool = False,
        busy_table_read: int = 0,
    ) -> StepObservation:
        self.driver.idle()
        if busy_table_read:
            self.driver.set_busy_table_read(busy_table_read)
        self.driver.set_wakeup_wb_delayed(
            pdest=pdest, rf_wen=rf_wen, valid=valid
        )
        observation = await self.step()
        if valid and not cancelled:
            self.model.apply_wakeup(pdest, rf_wen)
        return observation

    async def wakeup_iq_delayed(
        self,
        source: int,
        *,
        pdest: int,
        rf_wen: int = 1,
        rc_dest: int = 0,
        load_dependency: tuple[int, int, int] = (0, 0, 0),
        is0_lat: int = 1,
        cancelled: bool = False,
        busy_table_read: int = 0,
    ) -> StepObservation:
        self.driver.idle()
        if busy_table_read:
            self.driver.set_busy_table_read(busy_table_read)
        self.driver.set_wakeup_iq_delayed(
            source,
            pdest=pdest,
            rf_wen=rf_wen,
            rc_dest=rc_dest,
            load_dependency=load_dependency,
            is0_lat=is0_lat,
        )
        observation = await self.step()
        if not cancelled:
            self.model.apply_wakeup(pdest, rf_wen)
        return observation

    async def wakeup_iq(
        self,
        source: int,
        *,
        pdest: int,
        rf_wen: int = 1,
        rc_dest: int = 0,
        load_dependency: tuple[int, int, int] = (0, 0, 0),
        is0_lat: int = 1,
        cancelled: bool = False,
        og0_cancel_index: int | None = None,
        ld_cancel_lane: int | None = None,
        busy_table_read: int = 0,
    ) -> StepObservation:
        self.driver.idle()
        if busy_table_read:
            self.driver.set_busy_table_read(busy_table_read)
        self.driver.set_wakeup_iq(
            source,
            pdest=pdest,
            rf_wen=rf_wen,
            rc_dest=rc_dest,
            load_dependency=load_dependency,
            is0_lat=is0_lat,
        )
        if og0_cancel_index is not None:
            self.driver.set_og0_cancel(og0_cancel_index, 1)
        if ld_cancel_lane is not None:
            self.driver.set_ld_cancel(ld_cancel_lane, 1)
        observation = await self.step()
        if not cancelled:
            self.model.apply_wakeup(pdest, rf_wen)
        return observation

    async def response(
        self,
        *,
        final_success: int = 0,
        failed: int = 0,
        fu_type: int = 0,
    ) -> StepObservation:
        self.driver.idle()
        self.driver.set_response(
            final_success=final_success,
            failed=failed,
            fu_type=fu_type,
        )
        target_uid = self.last_issued_uid
        observation = await self.step()
        if target_uid is not None:
            if failed:
                self.model.fail(target_uid)
            if final_success:
                self.model.complete(target_uid)
        return observation

    async def flush(
        self,
        *,
        rob_value: int,
        flag: int = 0,
        level: int = 0,
        is_former: int = 0,
        valid: int = 1,
    ) -> StepObservation:
        self.driver.idle()
        self.driver.set_flush(
            rob_value=rob_value,
            flag=flag,
            level=level,
            is_former=is_former,
            valid=valid,
        )
        return await self.step()

    async def cancel(
        self,
        *,
        og0_index: int | None = None,
        ld_lane: int | None = None,
        value: int = 1,
    ) -> StepObservation:
        self.driver.idle()
        if og0_index is not None:
            self.driver.set_og0_cancel(og0_index, value)
        if ld_lane is not None:
            self.driver.set_ld_cancel(ld_lane, value)
        return await self.step()

    def port_widths(self) -> dict[str, int]:
        snapshot = self.outputs.sample()
        return {name: value.width for name, value in snapshot.items()}

    def sample_coverage(self, name: str, values: dict, metadata: dict | None = None):
        """Sample a formal group only after the caller has completed its comparison."""
        sampler = getattr(self.coverage, f"sample_{name}")
        return sampler(values, metadata=metadata)


__all__ = ["IssueQueueAluMulEnv", "WakeupObservation"]
