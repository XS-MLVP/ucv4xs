"""Transaction environment over the generated IssueQueueStaMou DUT."""

from dataclasses import asdict
from typing import Any

from toffee import CombStable, Execution, FallingEdge, RisingEdge, XCommClockBackend

from suites.backend.int_region.testbenches.iq_sta_mou.coverage import FunctionalCoverage
from suites.backend.int_region.testbenches.iq_sta_mou.env.bundle import CONTROL_SCHEMA, bind_ports
from suites.backend.int_region.testbenches.iq_sta_mou.transactions import (
    CycleView,
    DequeueView,
    IssueEntry,
    IssueQueueOracle,
    decode_outputs,
)


DEFAULT_CONTROL = {name: 0 for name in CONTROL_SCHEMA}
DEFAULT_CONTROL["deq_ready"] = 1


class IssueQueueEnv:
    """Own one real DUT's timing, public drives, sampling, and oracle bookkeeping."""

    def __init__(
        self,
        dut,
        coverage: FunctionalCoverage | None = None,
    ):
        self.dut = dut
        self.ports = bind_ports(dut)
        self.dut.InitClock("clock")
        self.backend = XCommClockBackend(dut)
        self.execution = Execution(self.backend)
        self.coverage = coverage or FunctionalCoverage()
        self.oracle = IssueQueueOracle()
        self.cycle_count = 0
        self.history: list[CycleView] = []
        self._idle_enq = IssueEntry(uid=0).to_bundle(valid=False)

    async def __aenter__(self):
        await self.execution.__aenter__()
        # Align once to the falling phase; every step then starts and ends
        # there, so pre-edge inputs and post-edge observations are distinct.
        await FallingEdge(self.dut.clock)
        return self

    async def __aexit__(self, exc_type, exc, tb):
        return await self.execution.__aexit__(exc_type, exc, tb)

    def _control(self, overrides: dict[str, Any] | None = None) -> dict[str, Any]:
        merged = dict(DEFAULT_CONTROL)
        if overrides:
            unknown = set(overrides) - set(merged)
            if unknown:
                raise ValueError(f"unknown control fields: {sorted(unknown)}")
            merged.update(overrides)
        return merged

    async def step(
        self,
        *,
        control: dict[str, Any] | None = None,
        enq0: IssueEntry | None = None,
        enq1: IssueEntry | None = None,
        enq0_valid: bool = True,
        enq1_valid: bool = True,
    ) -> CycleView:
        """Drive one full cycle and return post-edge sampled DUT outputs.

        Inputs are prepared on the falling edge and acceptance is determined
        from pre-rising ready.  Outputs are sampled after the rising-edge state
        update, which is the observable registered dequeue phase.
        """
        control_values = self._control(control)
        enq0_values = (
            self._idle_enq
            if enq0 is None
            else enq0.to_bundle(valid=enq0_valid)
        )
        enq1_values = (
            self._idle_enq
            if enq1 is None
            else enq1.to_bundle(valid=enq1_valid)
        )

        self.ports["control"].drive(control_values)
        self.ports["enq0"].drive(enq0_values)
        self.ports["enq1"].drive(enq1_values)
        await CombStable()

        await RisingEdge(self.dut.clock)
        await FallingEdge(self.dut.clock)
        output = decode_outputs(self.ports["outputs"].sample())
        ready = output["enq_ready"]
        accepted = []
        if not control_values["reset"]:
            if enq0 is not None and enq0_valid and ready and not control_values["flush_valid"]:
                accepted.append(enq0.uid)
                self.oracle.accept(enq0)
            if enq1 is not None and enq1_valid and ready and not control_values["flush_valid"]:
                accepted.append(enq1.uid)
                self.oracle.accept(enq1)

        deq = DequeueView(output["deq_valid"], output)
        self.oracle.observe(deq)
        self.cycle_count += 1
        view = CycleView(
            cycle=self.cycle_count,
            ready=ready,
            accepted=tuple(accepted),
            deq_valid=output["deq_valid"],
            deq_rob_idx_value=output["deq_rob_idx_value"],
            deq_fu_type=output["deq_fu_type"],
            valid_cnt=output["valid_cnt"],
            lrq_valid=output["lrq_valid"],
            lrq_sq_idx_value=output["lrq_sq_idx_value"],
            output=output,
            control=dict(control_values),
        )
        self.history.append(view)
        return view

    async def reset(self, cycles: int = 2) -> list[CycleView]:
        views = []
        for _ in range(cycles):
            views.append(await self.step(control={"reset": 1}))
        for _ in range(cycles):
            views.append(await self.step(control={"reset": 0}))
        return views

    async def offer(
        self,
        entry: IssueEntry,
        *,
        port: int = 0,
        timeout_cycles: int = 20,
        control: dict[str, Any] | None = None,
    ) -> CycleView:
        """Hold one legal request until its ready handshake is observed."""
        if port not in (0, 1):
            raise ValueError("port must be 0 or 1")
        for _ in range(timeout_cycles):
            view = await self.step(
                control=control,
                enq0=entry if port == 0 else None,
                enq1=entry if port == 1 else None,
            )
            if view.ready and not (control or {}).get("flush_valid", 0):
                return view
        raise TimeoutError(f"entry uid={entry.uid} was not accepted in {timeout_cycles} cycles")

    async def offer_dual(
        self,
        entry0: IssueEntry,
        entry1: IssueEntry,
        *,
        timeout_cycles: int = 20,
        control: dict[str, Any] | None = None,
    ) -> CycleView:
        for _ in range(timeout_cycles):
            view = await self.step(control=control, enq0=entry0, enq1=entry1)
            if view.ready and not (control or {}).get("flush_valid", 0):
                return view
        raise TimeoutError("dual offer was not accepted within timeout")

    async def receive(
        self,
        *,
        timeout_cycles: int = 20,
        control: dict[str, Any] | None = None,
    ) -> CycleView:
        """Advance until the first real dequeue-valid event, without filtering by value."""
        for _ in range(timeout_cycles):
            view = await self.step(control=control)
            if view.deq_valid:
                return view
        raise TimeoutError(f"no dequeue-valid observed in {timeout_cycles} cycles")

    async def transact(
        self,
        entry: IssueEntry,
        *,
        port: int = 0,
        receive_timeout: int = 20,
        control: dict[str, Any] | None = None,
    ) -> CycleView:
        """Send one accepted request and return the first later dequeue event."""
        accepted = await self.offer(entry, port=port, control=control)
        if accepted.deq_valid:
            return accepted
        return await self.receive(timeout_cycles=receive_timeout, control=control)

    async def idle(self, cycles: int = 1, control: dict[str, Any] | None = None) -> list[CycleView]:
        return [await self.step(control=control) for _ in range(cycles)]

    async def drain(self, entries: list[IssueEntry], cycles: int = 20) -> list[CycleView]:
        """Advance without new traffic and collect every emitted identity."""
        emitted: list[CycleView] = []
        remaining = {entry.uid for entry in entries}
        for _ in range(cycles):
            view = await self.step()
            if view.deq_valid:
                emitted.append(view)
                remaining.discard(view.deq_rob_idx_value)
            if not remaining:
                break
        return emitted

    async def finish(self, cycles: int = 4) -> list[CycleView]:
        """Observe a bounded quiet tail without injecting cleanup traffic."""
        return [await self.step() for _ in range(cycles)]

    def dequeue_fields(self, view: CycleView) -> dict[str, int]:
        return dict(view.output)

    def dequeued_views(self) -> list[CycleView]:
        return [view for view in self.history if view.deq_valid]

    def outstanding_uids(self) -> set[int]:
        return {entry.uid for entry in self.oracle.accepted} - self.oracle.issued

    def expected_for(self, uid: int) -> dict[str, int]:
        return self.oracle.expected_payload(uid)

    def oracle_report(self) -> dict[str, Any]:
        return {
            "cycles": self.cycle_count,
            "oracle": self.oracle.as_serializable(),
            "history": [asdict(view) for view in self.history],
        }
