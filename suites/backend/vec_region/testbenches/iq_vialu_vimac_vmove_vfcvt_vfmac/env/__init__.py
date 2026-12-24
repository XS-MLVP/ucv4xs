"""Transaction environment for IssueQueueVialuVimacVmoveVfcvtVfmac.

The environment binds every exported port exactly once, creates one owned
``Execution`` for clock advance, the single input driver, the full-port
snapshot monitor and the functional-coverage groups, and exposes a small
cycle/reset interface used by environment self-checks and later transaction
scenarios.
"""

from typing import Any, Mapping, Optional

from toffee import Execution, XCommClockBackend

from suites.backend.vec_region.testbenches.iq_vialu_vimac_vmove_vfcvt_vfmac.coverage import signal_groups

from .api import (
    EnqueueHandle,
    EnqueueRequest,
    IssueHandle,
    IssueQueueAPI,
    expected_issued_fields,
)
from .bundle import bind_ports
from .checker import IssueQueueChecker
from .driver import IssueQueueDriver
from .monitor import CycleSnapshot, IssueQueueMonitor


class IssueQueueEnvironment:
    """Owned real-DUT execution, input driver, snapshot monitor and checker."""

    def __init__(self, dut: Any) -> None:
        self.dut = dut
        self.dut.InitClock("clock")
        self.ports = bind_ports(dut)
        self.driver = IssueQueueDriver(dut.clock, self.ports)
        self.monitor = IssueQueueMonitor(dut.clock, self.ports)
        self.checker = IssueQueueChecker(self.monitor)
        self.api = IssueQueueAPI(self)
        self.backend = XCommClockBackend(dut.GetXClock())
        self.execution = Execution(
            self.backend,
            drivers=[self.driver],
            monitors=[self.monitor],
            coverage=signal_groups(dut, clock=self.backend.clock),
        )
        self._entered = False

    async def __aenter__(self) -> "IssueQueueEnvironment":
        if self._entered:
            raise RuntimeError("environment execution cannot be entered twice")
        await self.execution.__aenter__()
        self._entered = True
        return self

    async def __aexit__(self, exc_type: Any, exc: Any, traceback: Any) -> None:
        try:
            await self.execution.__aexit__(exc_type, exc, traceback)
        finally:
            self._entered = False

    async def cycle(
        self,
        overrides: Optional[Mapping[str, Any]] = None,
    ) -> CycleSnapshot:
        """Drive one input cycle and return its drive-stable port snapshot."""

        before = self.monitor.count
        await self.driver.send(overrides)
        return await self.monitor.wait_for(before + 1)

    async def idle(self, cycles: int = 1) -> CycleSnapshot:
        """Drive all-idle inputs for ``cycles`` rising edges."""

        if cycles <= 0:
            raise ValueError("idle cycles must be positive")
        snapshot = None
        for _ in range(cycles):
            snapshot = await self.cycle()
        return snapshot

    async def reset(
        self,
        cycles: int = 2,
        *,
        clear_history: bool = True,
    ) -> CycleSnapshot:
        """Assert asynchronous reset for ``cycles`` edges, then release it."""

        if cycles <= 0:
            raise ValueError("reset cycles must be positive")
        for _ in range(cycles):
            await self.cycle({"reset": 1})
        snapshot = await self.cycle({"reset": 0})
        if clear_history:
            self.monitor.clear()
        return snapshot

    def snapshots(self) -> tuple[CycleSnapshot, ...]:
        return self.monitor.snapshots

    def first_issue(self) -> CycleSnapshot:
        return self.checker.first_issue()

    # -- stable transaction API wrappers --------------------------------------

    def make_request(
        self,
        port: int,
        *,
        uid: Optional[str] = None,
        **fields: int,
    ) -> EnqueueRequest:
        return self.api.make_request(port, uid=uid, **fields)

    async def offer(
        self,
        requests: Any,
        *,
        flush: Optional[Mapping[str, Any]] = None,
        require_can_accept: bool = True,
        extra: Optional[Mapping[str, Any]] = None,
        settle_extra: Optional[Mapping[str, Any]] = None,
    ) -> list[EnqueueHandle]:
        if isinstance(requests, EnqueueRequest):
            requests = [requests]
        return await self.api.offer(
            list(requests),
            flush=flush,
            require_can_accept=require_can_accept,
            extra=extra,
            settle_extra=settle_extra,
        )

    async def wait_issue(self, **kwargs: Any) -> IssueHandle:
        return await self.api.wait_issue(**kwargs)

    def bind_issue(self, handle: EnqueueHandle, issue: IssueHandle) -> None:
        self.api.bind_issue(handle, issue)

    def check_issue(self, request: EnqueueRequest, issue: IssueHandle, **kwargs: Any) -> None:
        self.api.check_issue(request, issue, **kwargs)

    async def respond_success(self, handle: Any = None, **kwargs: Any) -> Any:
        return await self.api.respond_success(handle, **kwargs)

    async def respond_fail(self, handle: EnqueueHandle, **kwargs: Any) -> Any:
        return await self.api.respond_fail(handle, **kwargs)

    async def flush(self, **kwargs: Any) -> Any:
        return await self.api.flush(**kwargs)

    def finish_transactions(self) -> None:
        self.api.finish()


__all__ = [
    "EnqueueHandle",
    "EnqueueRequest",
    "IssueHandle",
    "IssueQueueEnvironment",
    "expected_issued_fields",
]
