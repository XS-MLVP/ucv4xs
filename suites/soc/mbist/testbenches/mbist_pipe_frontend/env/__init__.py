"""Transaction environment for MbistPipeFrontend."""

from contextlib import AsyncExitStack

from toffee import Execution, RisingEdge, XCommClockBackend

from suites.soc.mbist.testbenches.mbist_pipe_frontend.transactions import (
    AcceptedTransfer,
    ApiFinishSummary,
    DownstreamResponse,
    MbistRequest,
    RequestHandle,
    ResponseObservation,
    ResponseTimeout,
    TransactionApiError,
)

from .bundle import (
    DOWNSTREAM_INPUT_SCHEMA,
    INPUT_SCHEMA,
    OUTPUT_SCHEMA,
    REQUEST_SCHEMA,
    RESET_SCHEMA,
    PinSnapshot,
    PortBinding,
    PortBindingError,
)
from .driver import StimulusDriver
from .monitor import PortMonitor


class MbistEnv:
    """Own one DUT clock domain and expose transactional stimulus/sampling APIs."""

    def __init__(self, native_dut, ut_check):
        from suites.soc.mbist.testbenches.mbist_pipe_frontend.checker import MbistChecker

        self.dut = native_dut
        self.binding = PortBinding.from_dut(native_dut)
        self.driver = StimulusDriver(self.binding)
        native_dut.InitClock("clock")
        self.backend = XCommClockBackend(native_dut)
        self.monitor = PortMonitor(self.binding)
        self.checker = MbistChecker(ut_check)
        self.execution = Execution(self.backend)
        self._stack = AsyncExitStack()
        self._started = False
        self._next_uid = 1
        self._ledger: dict[int, dict] = {}

    async def __aenter__(self) -> "MbistEnv":
        await self._stack.enter_async_context(self.execution)
        await self._stack.enter_async_context(self.monitor.start(self.execution))
        self._started = True
        return self

    async def __aexit__(self, exc_type, exc, tb):
        try:
            return await self._stack.__aexit__(exc_type, exc, tb)
        finally:
            self.backend.close()
            self._started = False

    def _require_started(self) -> None:
        if not self._started:
            raise RuntimeError("MbistEnv must be entered before advancing clock edges")

    async def step(self) -> PinSnapshot:
        """Advance exactly one rising edge and consume its full-port snapshot."""
        self._require_started()
        await RisingEdge(self.binding.clock_pin)
        return await self.monitor.recv()

    async def reset(self) -> tuple[PinSnapshot, PinSnapshot]:
        """Drive reset across one rising edge, release it, and capture both edges."""
        self.driver.drive_request_idle()
        self.driver.drive_response(DownstreamResponse())
        self.driver.drive_reset(True)
        asserted = await self.step()
        self.driver.drive_reset(False)
        released = await self.step()
        return asserted, released

    def drive_request(
        self,
        request: MbistRequest,
        response: DownstreamResponse | None = None,
    ) -> None:
        """Set one transaction and optional downstream levels before the next edge."""
        if response is not None:
            self.driver.drive_response(response)
        self.driver.drive_request(request)

    def drive_response(self, response: DownstreamResponse) -> None:
        self.driver.drive_response(response)

    def clear_request(self) -> None:
        self.driver.drive_request_idle()

    async def pulse(
        self,
        request: MbistRequest,
        response: DownstreamResponse | None = None,
    ) -> PinSnapshot:
        """Drive one request through one rising edge, then return to request idle."""
        self.drive_request(request, response)
        snapshot = await self.step()
        self.clear_request()
        return snapshot

    async def hold(
        self,
        request: MbistRequest,
        response: DownstreamResponse,
        *,
        cycles: int,
    ) -> list[PinSnapshot]:
        """Hold one request for a bounded number of rising edges."""
        if cycles <= 0:
            raise ValueError("cycles must be positive")
        self.drive_request(request, response)
        snapshots = [await self.step() for _ in range(cycles)]
        return snapshots

    async def idle_edges(self, cycles: int = 1) -> list[PinSnapshot]:
        if cycles <= 0:
            raise ValueError("cycles must be positive")
        self.clear_request()
        return [await self.step() for _ in range(cycles)]

    def offer(
        self,
        request: MbistRequest,
        response: DownstreamResponse | None = None,
        *,
        allow_invalid_array: bool = False,
    ) -> RequestHandle:
        """Drive a validated request without advancing the clock or claiming acceptance."""
        if not isinstance(request, MbistRequest):
            raise TypeError("request must be an MbistRequest")
        if (
            not allow_invalid_array
            and not request.all_arrays
            and not 0x00 <= request.array <= 0xF5
        ):
            raise ValueError(
                "array must be in 0x00..0xF5 for a legal request; "
                "pass allow_invalid_array=True only for an explicit negative probe"
            )
        uid = self._next_uid
        self._next_uid += 1
        self.drive_request(request, response)
        self._ledger[uid] = {
            "request": request,
            "accepted": None,
            "response_cycle": None,
        }
        return RequestHandle(uid=uid, request=request)

    async def accept(
        self,
        handle: RequestHandle,
        *,
        keep_request: bool = True,
    ) -> AcceptedTransfer:
        """Advance one edge and record the physical acceptance snapshot."""
        if not isinstance(handle, RequestHandle):
            raise TypeError("handle must be a RequestHandle")
        state = self._ledger.get(handle.uid)
        if state is None:
            raise TransactionApiError(f"unknown request handle {handle.uid}")
        if state["accepted"] is not None:
            raise TransactionApiError(f"request {handle.uid} was already accepted")
        snapshot = await self.step()
        accepted = AcceptedTransfer(
            uid=handle.uid,
            request=handle.request,
            cycle=snapshot.cycle,
            snapshot=snapshot,
        )
        state["accepted"] = accepted
        if not keep_request:
            self.clear_request()
        return accepted

    async def wait_response(
        self,
        accepted: AcceptedTransfer,
        *,
        response: DownstreamResponse | None = None,
        max_cycles: int = 4,
        require_ack: bool = True,
    ) -> ResponseObservation:
        """Observe the first ack within a bounded number of additional rising edges."""
        if not isinstance(accepted, AcceptedTransfer):
            raise TypeError("accepted must be an AcceptedTransfer")
        state = self._ledger.get(accepted.uid)
        if state is None or state["accepted"] is not accepted:
            raise TransactionApiError(
                f"transaction {accepted.uid} has no matching accepted transfer"
            )
        if max_cycles < 0:
            raise ValueError("max_cycles must be non-negative")
        if response is not None:
            self.drive_response(response)

        snapshot = accepted.snapshot
        if snapshot.outputs["mbist_ack"]:
            state["response_cycle"] = accepted.cycle
            return ResponseObservation(
                uid=accepted.uid,
                request=accepted.request,
                accepted_cycle=accepted.cycle,
                response_cycle=accepted.cycle,
                snapshot=snapshot,
                ack=1,
            )

        for _ in range(max_cycles):
            snapshot = await self.step()
            if snapshot.outputs["mbist_ack"]:
                state["response_cycle"] = snapshot.cycle
                return ResponseObservation(
                    uid=accepted.uid,
                    request=accepted.request,
                    accepted_cycle=accepted.cycle,
                    response_cycle=snapshot.cycle,
                    snapshot=snapshot,
                    ack=1,
                )

        observation = ResponseObservation(
            uid=accepted.uid,
            request=accepted.request,
            accepted_cycle=accepted.cycle,
            response_cycle=None,
            snapshot=snapshot,
            ack=0,
        )
        if require_ack:
            raise ResponseTimeout(
                f"request {accepted.uid} did not produce mbist_ack within "
                f"{max_cycles} cycles after acceptance"
            )
        return observation

    async def send(
        self,
        request: MbistRequest,
        response: DownstreamResponse | None = None,
        *,
        max_cycles: int = 4,
        require_ack: bool = True,
        allow_invalid_array: bool = False,
    ) -> ResponseObservation:
        """Offer, accept, and perform a bounded wait for one completion."""
        handle = self.offer(
            request,
            response,
            allow_invalid_array=allow_invalid_array,
        )
        accepted = await self.accept(handle, keep_request=True)
        return await self.wait_response(
            accepted,
            max_cycles=max_cycles,
            require_ack=require_ack,
        )

    def finish(self) -> ApiFinishSummary:
        """Return strict transaction accounting without stepping or clearing DUT state."""
        accepted = sum(
            1 for state in self._ledger.values() if state["accepted"] is not None
        )
        completed = {
            uid: int(state["response_cycle"])
            for uid, state in self._ledger.items()
            if state["response_cycle"] is not None
        }
        outstanding = tuple(
            uid
            for uid, state in self._ledger.items()
            if state["accepted"] is not None and state["response_cycle"] is None
        )
        return ApiFinishSummary(
            offered=len(self._ledger),
            accepted=accepted,
            completed=completed,
            outstanding=outstanding,
        )

    def width_metadata(self) -> dict[str, dict[str, int]]:
        return self.binding.width_metadata()

    def check_reset_control(self, snapshot):
        """Validate reset assertion and release observations."""
        return self.checker.check_reset_control(snapshot)

    def check_reset_return(self, snapshot, *, fresh_marker):
        """Validate that reset suppresses stale pipeline return data."""
        return self.checker.check_reset_return(snapshot, fresh_marker=fresh_marker)

    def check_reset_fresh_response(self, snapshot, fresh_marker):
        """Validate the first post-reset response marker."""
        return self.checker.check_reset_fresh_response(snapshot, fresh_marker)

    def check_pipeline_route(self, *args, **kwargs):
        """Validate one selected pipeline endpoint and payload."""
        return self.checker.check_pipeline_route(*args, **kwargs)

    def check_sram_route(self, *args, **kwargs):
        """Validate one selected SRAM endpoint and payload."""
        return self.checker.check_sram_route(*args, **kwargs)

    def check_invalid_request(self, *args, **kwargs):
        """Validate rejection behavior for an invalid array selector."""
        return self.checker.check_invalid_request(*args, **kwargs)

    def check_direct_return(self, *args, **kwargs):
        """Validate a direct SRAM return transaction."""
        return self.checker.check_direct_return(*args, **kwargs)

    def check_pipeline_ack(self, *args, **kwargs):
        """Validate that only the selected pipeline may acknowledge."""
        return self.checker.check_pipeline_ack(*args, **kwargs)

    def record_ack_coverage(self, *args, **kwargs):
        """Record one observed acknowledgement category."""
        return self.checker.record_ack_coverage(*args, **kwargs)

    def record_response_phase(self, *args, **kwargs):
        """Record one observed response phase."""
        return self.checker.record_response_phase(*args, **kwargs)

    def record_pipeline_return(self, *args, **kwargs):
        """Record one observed pipeline return source."""
        return self.checker.record_pipeline_return(*args, **kwargs)

    def record_stream(self, *args, **kwargs):
        """Record one observed request-stream category."""
        return self.checker.record_stream(*args, **kwargs)

    def record_pipeline_access(self, *args, **kwargs):
        """Record one observed pipeline access kind."""
        return self.checker.record_pipeline_access(*args, **kwargs)

    def record_selection(self, *args, **kwargs):
        """Record one observed selector/route choice."""
        return self.checker.record_selection(*args, **kwargs)

    def compare_record(self, *args, **kwargs):
        """Compare one transaction-level matrix observation."""
        return self.checker.compare_record(*args, **kwargs)


__all__ = [
    "DOWNSTREAM_INPUT_SCHEMA",
    "INPUT_SCHEMA",
    "OUTPUT_SCHEMA",
    "REQUEST_SCHEMA",
    "RESET_SCHEMA",
    "MbistEnv",
    "PinSnapshot",
    "PortBinding",
    "PortBindingError",
]
