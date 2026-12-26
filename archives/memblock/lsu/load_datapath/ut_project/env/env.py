"""Transaction environment for LoadUnitDataPath.

One Execution owns one XCommClockBackend, one unique input driver, one
same-edge SamplingMonitor and one checker.  Tests call transaction-level
methods (reset / run_transactions / offer / run_schedule / finish); they never
touch raw DUT pins or advance clocks directly.

Phase boundaries are explicit:
- emission: _send_cycle calls driver.send(CycleInput), which drives one cycle
  of validated transaction inputs before exactly one rising edge;
- acceptance: the DUT has no ready signal, so a valid S1 request is accepted at
  that rising edge and only then increments checker.accepted;
- response/completion: the aligned S2 response is driven on the following
  cycle and captured in the same monitor snapshot; the checker compares the
  resulting S3 output beat on the next rising edge and increments compared;
- end: finish() issues only idle tail cycles until all accepted obligations are
  compared or cancelled, and rejects timeout, leftover shadow valid or a
  missing min_accepted obligation.
"""

from __future__ import annotations

import asyncio
from dataclasses import replace
from typing import Sequence

from toffee import Execution, Scoreboard, XCommClockBackend

from checker import LoadUnitDataPathChecker
from env.bundle import PortOwnership, bind_dut_channels
from env.coverage_binding import CoverageRecorder
from env.driver import LoadUnitDataPathDriver
from env.monitor import make_monitor
from transactions import CycleInput, LoadTransaction, S1Meta, S2Response


class LoadUnitDataPathEnv:
    """Async transaction environment; use as ``async with env:``."""

    def __init__(self, dut) -> None:
        self.dut = dut
        dut.InitClock("clock")
        self.channels = bind_dut_channels(dut)
        self.ownership = PortOwnership()
        self.clock = self.channels.clock.leaves["clock"]

        self.ownership.claim(self.channels.clock, "toffee-clock-backend", role="clock")
        self.channels.claim_driver(
            self.ownership,
            "loadunit-env-driver",
            "reset",
            "s1_meta",
            "s2_response",
        )
        self.channels.claim_monitor(
            self.ownership,
            "loadunit-env-monitor",
            "s3_output",
        )

        self.backend = XCommClockBackend(dut.GetXClock())
        self.driver = LoadUnitDataPathDriver(self.channels, clock=self.clock)
        self.monitor = make_monitor(
            self.channels,
            clock=self.clock,
            scenario_provider=lambda: self.driver.current_scenario,
            capacity=256,
        )
        self.scoreboard = Scoreboard("LoadUnitDataPath.s3_output")
        self.coverage_recorder = CoverageRecorder(capture=True)
        self.checker = LoadUnitDataPathChecker(
            scoreboard=self.scoreboard,
            on_compared=self.coverage_recorder.sample_record,
            on_reset=self.coverage_recorder.sample_reset,
            on_bubble=self.coverage_recorder.sample_bubble,
        )

        self._execution: Execution | None = None
        self._checker_task: asyncio.Task[None] | None = None
        self._checker_error: BaseException | None = None
        self._checker_error_raised = False
        self._processed_event = asyncio.Event()
        self._processed_count = 0
        self._sent_count = 0
        self._entered = False
        self._closed = False

    async def _checker_loop(self) -> None:
        try:
            while True:
                transfer = await self.monitor.recv()
                snapshot = transfer.value
                self.checker.on_snapshot(snapshot)
                self._processed_count += 1
                self._processed_event.set()
        except asyncio.CancelledError:
            raise
        except BaseException as error:
            self._checker_error = error
            self._processed_event.set()
            raise

    def _raise_checker_error(self) -> None:
        assert self._checker_error is not None
        self._checker_error_raised = True
        raise self._checker_error

    async def _wait_processed(self, target_count: int, *, timeout: float = 10.0) -> None:
        while self._processed_count < target_count:
            if self._checker_error is not None:
                self._raise_checker_error()
            self._processed_event.clear()
            try:
                await asyncio.wait_for(self._processed_event.wait(), timeout=timeout)
            except asyncio.TimeoutError as error:
                raise AssertionError(
                    f"checker did not process rising edge count {target_count} "
                    f"(processed={self._processed_count})"
                ) from error
        if self._checker_error is not None:
            self._raise_checker_error()

    def _require_active(self) -> None:
        if not self._entered or self._closed:
            raise RuntimeError("LoadUnitDataPathEnv is not active")
        if self._execution is None or self._execution.reactor is None:
            raise RuntimeError("LoadUnitDataPathEnv has no active Execution")

    async def __aenter__(self) -> "LoadUnitDataPathEnv":
        if self._entered:
            raise RuntimeError("LoadUnitDataPathEnv cannot be entered twice")
        self._execution = Execution(
            self.backend,
            drivers=[self.driver],
            monitors=[self.monitor],
        )
        await self._execution.__aenter__()
        self._entered = True
        self._checker_task = asyncio.create_task(
            self._checker_loop(), name="loadunitdatapath-checker"
        )
        return self

    async def __aexit__(self, exc_type, exc, traceback) -> None:
        primary = exc
        task = self._checker_task
        self._checker_task = None
        if task is not None:
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass
            except BaseException as error:
                if self._checker_error is None:
                    self._checker_error = error
        if primary is None and self._checker_error is not None and not self._checker_error_raised:
            primary = self._checker_error
            self._checker_error_raised = True
        if primary is None and self.checker.outstanding != 0:
            primary = AssertionError(
                "environment closed with unsettled accepted transactions: "
                f"outstanding={self.checker.outstanding}, accepted={self.checker.accepted}, "
                f"compared={self.checker.compared}, cancelled={self.checker.cancelled}"
            )
        execution = self._execution
        self._execution = None
        self._closed = True
        try:
            if execution is not None:
                await execution.__aexit__(
                    type(primary) if primary is not None else None,
                    primary,
                    primary.__traceback__ if primary is not None else None,
                )
        finally:
            self.backend.close()
        if primary is not None and exc is None:
            raise primary

    async def aclose(self) -> None:
        await self.__aexit__(None, None, None)

    async def _send_cycle(self, cycle: CycleInput) -> None:
        self._require_active()
        await self.driver.send(cycle)
        self._sent_count += 1
        await self._wait_processed(self._sent_count)

    async def reset(self, *, cycles: int = 1, scenario: str | None = None) -> "LoadUnitDataPathEnv":
        """Assert asynchronous active-high reset for cycles rising edges, then release."""
        if cycles < 1:
            raise ValueError("reset cycles must be >= 1")
        idle_s1 = S1Meta.idle().with_scenario(scenario)
        idle_s2 = S2Response.idle()
        for _ in range(cycles):
            await self._send_cycle(
                CycleInput(reset=True, s1_meta=idle_s1, s2_response=idle_s2)
            )
        await self._send_cycle(
            CycleInput(reset=False, s1_meta=idle_s1, s2_response=idle_s2)
        )
        return self

    async def run_schedule(self, cycles: Sequence[CycleInput]) -> "LoadUnitDataPathEnv":
        """Execute an explicit transaction-level cycle schedule."""
        for cycle in cycles:
            if not isinstance(cycle, CycleInput):
                raise TypeError("run_schedule expects CycleInput entries")
            await self._send_cycle(cycle)
        return self

    async def run_transactions(
        self,
        transactions: Sequence[LoadTransaction | tuple[S1Meta, S2Response]],
        *,
        gaps: Sequence[int] | None = None,
        scenario: str | None = None,
    ) -> "LoadUnitDataPathEnv":
        """Drive aligned S1/S2 transactions, optionally separated by bubbles."""
        items: list[LoadTransaction] = []
        for item in transactions:
            if isinstance(item, LoadTransaction):
                txn = item
            elif isinstance(item, tuple) and len(item) == 2:
                txn = LoadTransaction(item[0], item[1])
            else:
                raise TypeError(
                    "transactions must contain LoadTransaction or (S1Meta, S2Response)"
                )
            if scenario is not None and txn.meta.scenario is None:
                txn = txn.with_scenario(scenario)
            items.append(txn)
        if gaps is not None:
            if len(gaps) != max(0, len(items) - 1):
                raise ValueError(
                    f"gaps must have {max(0, len(items) - 1)} entries for {len(items)} transactions"
                )
            if any(isinstance(g, bool) or not isinstance(g, int) or g < 0 for g in gaps):
                raise ValueError("gaps must be non-negative integers")

        schedule: list[CycleInput] = []

        def ensure(index: int) -> None:
            while len(schedule) <= index:
                schedule.append(CycleInput())

        cursor = 0
        for index, txn in enumerate(items):
            prev_scenario = items[index - 1].meta.scenario if index > 0 else None
            gap_start = cursor + 1
            if index > 0:
                cursor += 1 + (gaps[index - 1] if gaps is not None else 0)
            ensure(cursor)
            ensure(cursor + 1)
            # Tag idle bubble cycles between transactions with the preceding
            # transaction's scenario metadata so coverage can classify the
            # observed bubble beat without changing any driven pin value.
            if prev_scenario is not None:
                for cycle_index in range(gap_start, cursor):
                    idle_meta = schedule[cycle_index].s1_meta
                    if idle_meta.scenario is None and not idle_meta.valid:
                        schedule[cycle_index] = replace(
                            schedule[cycle_index],
                            s1_meta=idle_meta.with_scenario(prev_scenario),
                        )
            schedule[cursor] = replace(schedule[cursor], s1_meta=txn.meta)
            schedule[cursor + 1] = replace(
                schedule[cursor + 1], s2_response=txn.response
            )
        if items:
            ensure(cursor + 2)
        await self.run_schedule(schedule)
        return self

    async def offer(
        self,
        meta: S1Meta,
        response: S2Response,
        *,
        scenario: str | None = None,
    ) -> "LoadUnitDataPathEnv":
        return await self.run_transactions(
            [LoadTransaction(meta, response)], scenario=scenario
        )

    async def finish(
        self,
        *,
        timeout_cycles: int = 8,
        observe_cycles: int = 1,
        min_accepted: int = 0,
    ) -> "LoadUnitDataPathEnv":
        """Settle all accepted transactions with bounded idle tail cycles.

        min_accepted lets a caller state its acceptance obligation for the
        exercised window (for example require at least one real transaction);
        failure is reported at this completion checkpoint instead of silently
        passing a zero-acceptance run.  Tail cycles are plain idle inputs and
        never reset, inject a response, or issue an unplanned transaction.
        """
        self._require_active()
        if timeout_cycles < 0 or observe_cycles < 0:
            raise ValueError("timeout_cycles and observe_cycles must be >= 0")
        if isinstance(min_accepted, bool) or not isinstance(min_accepted, int) or min_accepted < 0:
            raise ValueError("min_accepted must be a non-negative integer")
        accepted_before = self.checker.accepted
        cycles = 0
        while self.checker.outstanding > 0 and cycles < timeout_cycles:
            await self._send_cycle(CycleInput())
            cycles += 1
        if self.checker.outstanding != 0:
            raise AssertionError(
                "finish timed out with unsettled accepted transactions: "
                f"outstanding={self.checker.outstanding}, accepted={self.checker.accepted}, "
                f"compared={self.checker.compared}, cancelled={self.checker.cancelled}"
            )
        for _ in range(observe_cycles):
            await self._send_cycle(CycleInput())
        if self.checker.accepted != accepted_before:
            raise AssertionError("finish tail cycles accepted unexpected transactions")
        if self.checker.accepted < min_accepted:
            raise AssertionError(
                f"finish required at least {min_accepted} accepted transactions, "
                f"observed {self.checker.accepted}"
            )
        if self.checker.s3_valid or self.checker.s2_valid:
            raise AssertionError(
                "finish left shadow pipeline valid state: "
                f"s2_valid={self.checker.s2_valid}, s3_valid={self.checker.s3_valid}"
            )
        return self
