"""Transaction-level agent assembling the PtwCache driver and monitor."""

import asyncio

from toffee import AnyOf, SimTimeout, TaskComplete, XEventKind

from suites.memblock.mmu.testbenches.ptwcache.transactions import AcceptedRequest, Request, RequestHandle

from .driver import PtwCacheDriver
from .monitor import PtwCacheMonitor


class PtwCacheAgent:
    """Expose issued, accepted, response and finish phases through one owner."""

    def __init__(self, env):
        self.env = env
        self.driver = PtwCacheDriver(env)
        self.monitor = PtwCacheMonitor(env)
        self._next_uid = 0
        self._request_lock = asyncio.Lock()
        self._issue_tasks = {}
        self._handles = {}
        self._accepted = []
        self._outstanding = []
        self._completed = []
        self._unexpected = []

    async def initialize(self):
        await self.driver.initialize()

    async def reset(self, cycles=2):
        await self._cancel_open_issues()
        await self.driver.reset(cycles=cycles)
        self._accepted.clear()
        self._outstanding.clear()
        self._completed.clear()
        self._unexpected.clear()

    async def _cancel_open_issues(self):
        tasks = list(self._issue_tasks.values())
        for task in tasks:
            if not task.done():
                task.cancel()
        for task in tasks:
            try:
                await task
            except (asyncio.CancelledError, Exception):
                pass
        self._issue_tasks.clear()
        self._handles.clear()

    @property
    def accepted_requests(self):
        return tuple(self._accepted)

    @property
    def outstanding_count(self):
        return len(self._outstanding)

    @property
    def completed_count(self):
        return len(self._completed)

    @property
    def issued_count(self):
        return len(self._accepted) + len(self._issue_tasks)

    async def issue_request(self, request):
        if not isinstance(request, Request):
            raise TypeError("issue_request expects a Request")
        uid = self._next_uid
        self._next_uid += 1
        handle = RequestHandle(uid=uid, request=request)
        task = asyncio.ensure_future(self._accept_and_record(handle))
        self._issue_tasks[uid] = task
        self._handles[uid] = handle
        return handle

    async def _accept_and_record(self, handle):
        try:
            async with self._request_lock:
                await self.driver.send_request(handle.request)
        finally:
            self._issue_tasks.pop(handle.uid, None)
        accepted = AcceptedRequest(uid=handle.uid, request=handle.request)
        self._accepted.append(accepted)
        self._outstanding.append(accepted)
        return accepted

    async def wait_accepted(self, handle, timeout_cycles=50):
        if not isinstance(handle, RequestHandle):
            raise TypeError("wait_accepted expects a RequestHandle")
        for accepted in self._accepted:
            if accepted.uid == handle.uid:
                return accepted
        task = self._issue_tasks.get(handle.uid)
        if task is None:
            raise RuntimeError(f"no pending request for handle uid={handle.uid}")
        event = await AnyOf(
            TaskComplete(task),
            SimTimeout(timeout_cycles, clock=self.env.dut.clock),
        )
        if event.kind is XEventKind.TIMEOUT:
            task.cancel()
            try:
                await task
            except (asyncio.CancelledError, Exception):
                pass
            self._issue_tasks.pop(handle.uid, None)
            await self.driver.abort_request()
            raise TimeoutError(
                f"PtwCache request uid={handle.uid} not accepted within "
                f"{timeout_cycles} cycles"
            )
        return event.value

    async def send_request(self, request, timeout_cycles=50):
        handle = await self.issue_request(request)
        return await self.wait_accepted(handle, timeout_cycles=timeout_cycles)

    async def send_refill(self, refill):
        await self.driver.send_refill(refill)

    async def send_wakeup(self, wakeup):
        return await self.driver.send_wakeup(wakeup)

    async def apply_context(self, context):
        await self.driver.apply_context(context)

    async def pulse_sfence(self, sfence):
        await self.driver.pulse_sfence(sfence)

    async def set_pbmt(self, machine_pbmte, hypervisor_pbmte):
        await self.driver.set_pbmt(machine_pbmte, hypervisor_pbmte)

    async def set_resp_ready(self, ready):
        await self.driver.set_resp_ready(ready)

    async def tick(self, cycles=1):
        await self.driver.tick(cycles=cycles)

    async def recv_response(self, timeout_cycles=50):
        await self.driver.set_resp_ready(1)
        task = asyncio.ensure_future(self.monitor.resp_monitor.recv())
        event = await AnyOf(
            TaskComplete(task),
            SimTimeout(timeout_cycles, clock=self.env.dut.clock),
        )
        if event.kind is XEventKind.TIMEOUT:
            task.cancel()
            try:
                await task
            except (asyncio.CancelledError, Exception):
                pass
            await self.driver.set_resp_ready(0)
            raise TimeoutError(
                f"no PtwCache response within {timeout_cycles} cycles"
            )
        transfer = event.value
        await self.driver.set_resp_ready(0)
        response = transfer.value
        if self._outstanding:
            accepted = self._outstanding.pop(0)
            self._completed.append((accepted, response))
        else:
            self._unexpected.append(response)
        return response

    async def wait_response(self, handle, timeout_cycles=50):
        accepted = await self.wait_accepted(handle, timeout_cycles=timeout_cycles)
        if self._outstanding and self._outstanding[0].uid != accepted.uid:
            raise RuntimeError(
                f"uid={accepted.uid} is not the oldest outstanding request "
                f"uid={self._outstanding[0].uid}"
            )
        response = await self.recv_response(timeout_cycles=timeout_cycles)
        self._check_echo(accepted, response)
        return response

    @staticmethod
    def _check_echo(accepted, response):
        request = accepted.request
        expected = {
            "vpn": request.vpn,
            "s2xlate": request.s2xlate,
            "source": request.source,
            "is_first": int(request.is_first),
            "isHptwReq": int(request.is_hptw_req),
            "toHptw_id": request.hptw_id,
        }
        actual = {
            "vpn": response.vpn,
            "s2xlate": response.s2xlate,
            "source": response.source,
            "is_first": response.is_first,
            "isHptwReq": response.isHptwReq,
            "toHptw_id": response.toHptw_id,
        }
        if actual != expected:
            raise ValueError(
                f"response identity mismatch for uid={accepted.uid}: "
                f"expected {expected}, got {actual}"
            )

    async def finish(self, timeout_cycles=40, observe_cycles=2):
        if timeout_cycles is None or timeout_cycles < 0:
            raise ValueError("timeout_cycles must be non-negative")
        if type(observe_cycles) is not int or observe_cycles < 0:
            raise ValueError("observe_cycles must be a non-negative int")
        if self._issue_tasks:
            uids = sorted(self._issue_tasks)
            raise TimeoutError(f"requests issued but not accepted: uid={uids}")
        if self._outstanding:
            uids = [item.uid for item in self._outstanding]
            raise TimeoutError(f"accepted requests without response: uid={uids}")
        if self._unexpected:
            raise RuntimeError(
                f"received {len(self._unexpected)} response(s) without accepted request"
            )
        for _ in range(observe_cycles):
            await self.tick(1)
            snapshot = self.env.outputs["resp"].sample()
            if snapshot["io_resp_valid"].as_int():
                raise RuntimeError(
                    "unexpected extra response valid after completion"
                )
        return {
            "accepted": len(self._accepted),
            "completed": len(self._completed),
            "outstanding": 0,
        }
