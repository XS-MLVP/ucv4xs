"""Own one native Execution and expose only valid-only transaction windows."""

import asyncio

from toffee import Agent, CombStable, Execution, FallingEdge, SamplingMonitor, XCommClockBackend

from suites.cache.l2.testbenches.mshr_buffer.checker import MSHRBufferChecker

from .bundle import MSHRBufferBundle
from .driver import MSHRBufferDriver
from .monitor import MSHRBufferMonitor
from .transactions import CycleRequest, MonitorSnapshot, Phase, ResponseObservation


class MSHRBufferAgent:
    """Drive at clock low, then compare the first settled response for the edge."""

    def __init__(self, native_dut):
        bundle = MSHRBufferBundle(native_dut)
        clock = bundle.claim_clock("MSHRBufferAgent.Execution")
        self._backend = XCommClockBackend(clock)
        self._driver = MSHRBufferDriver(bundle)
        self._monitor = MSHRBufferMonitor(bundle, clock)
        self._samples = SamplingMonitor(FallingEdge(bundle.clock), capture=lambda _event: self._monitor.capture())
        sampler = Agent("mshr_buffer sampler", monitors={"response": self._samples})
        self._execution = Execution(self._backend, agents=(sampler,))
        self._checker = MSHRBufferChecker()
        self._edge = 0
        self._timestamp = 0
        self._offer = None
        self._active = False
        self._finished = False
        self._cancelled = False

    async def __aenter__(self):
        await self._execution.__aenter__()
        self._active = True
        return self

    async def __aexit__(self, exc_type, exc, traceback):
        self._active = False
        if exc_type is None and not (self._finished or self._cancelled):
            error = AssertionError("MSHRBuffer scenario exited without finish() or cancel()")
            await self._execution.__aexit__(type(error), error, error.__traceback__)
            raise error
        return await self._execution.__aexit__(exc_type, exc, traceback)

    def _require_active(self) -> None:
        if not self._active or self._finished or self._cancelled:
            raise RuntimeError("MSHRBuffer transactions require an active, open environment")
        if self._offer is not None:
            raise RuntimeError("An earlier MSHRBuffer window is still outstanding")

    async def _window(self, request: CycleRequest, phase: Phase, *, drive: bool):
        self._require_active()
        if type(request) is not CycleRequest:
            raise TypeError("MSHRBuffer windows require a CycleRequest")
        self._offer = request
        self._monitor.require_low()
        start_tick = self._monitor.half_tick
        if drive:
            self._driver.drive(request)
        await CombStable()
        if self._monitor.half_tick != start_tick:
            raise AssertionError("Combination settle advanced the MSHRBuffer clock")
        pre_edge = self._monitor.inputs()
        if phase is Phase.EDGE_SETTLED:
            # A falling edge is past response-register propagation and still
            # before the next rising edge. The native tick checks any skipped
            # or extra edge. Monitor delivery has a wall-clock bound as well.
            async with asyncio.timeout(5):
                sample = await self._samples.recv()
            tick, settled_inputs, response = sample.value
            if tick != start_tick + 2:
                raise AssertionError(f"Expected exactly one MSHRBuffer rising edge: {start_tick=} {tick=}")
            if settled_inputs != pre_edge:
                raise AssertionError("MSHRBuffer inputs changed across the sampling window")
            self._edge += 1
        else:
            tick, pre_edge, response = self._monitor.capture()
            if tick != start_tick:
                raise AssertionError("Off-edge MSHRBuffer sampling advanced the clock")

        self._timestamp += 1
        snapshot = MonitorSnapshot(self._edge, self._timestamp, phase, pre_edge, response)
        sampled = snapshot.inputs
        print(
            "MSHRBuffer snapshot "
            f"edge={snapshot.edge} half_tick={tick} phase={phase.value} "
            f"reset={int(sampled.reset)} "
            f"io_w_1_valid={int(sampled.w1.valid)} "
            f"io_w_1_id=0x{sampled.w1.raw_id:02x} "
            f"io_w_1_data=0x{sampled.w1.data:0128x} "
            f"io_r_valid={int(sampled.read.valid)} "
            f"io_r_id=0x{sampled.read.raw_id:02x} "
            f"io_resp_data_data=0x{snapshot.response:0128x}",
            flush=True,
        )
        result = self._checker.check(snapshot, request)
        self._offer = None
        return result

    async def transact(self, request: CycleRequest) -> ResponseObservation:
        """Emit one complete request window and return its settled response sample.

        The return value proves the input was sampled at the edge. This leaf has
        no ready or acknowledgment signal, so it cannot prove producer acceptance.
        """
        return await self._window(request, Phase.EDGE_SETTLED, drive=True)

    async def cycle(self, request: CycleRequest) -> ResponseObservation:
        """Compatibility alias for transact()."""
        return await self.transact(request)

    async def between_edges(self, request: CycleRequest) -> ResponseObservation:
        return await self._window(request, Phase.BETWEEN_EDGES, drive=True)

    def check_response(self, observation: ResponseObservation, *, expected: int) -> None:
        """Check a fixed answer against this observation through the same comparator."""
        self._checker.compare_response(observation.snapshot, expected, observation.known_mask)

    async def cancel(self) -> None:
        """End this harness scenario without claiming DUT cancellation or finish.

        Drive request valid bits low and settle without advancing Execution. Any
        issued request's acceptance and completion remain unknown to this leaf.
        """
        self._require_active()
        start_tick = self._monitor.half_tick
        self._driver.drive(CycleRequest())
        await CombStable()
        if self._monitor.half_tick != start_tick:
            raise AssertionError("Cancellation advanced the MSHRBuffer clock")
        self._cancelled = True

    async def finish(
        self, *, timeout_cycles: int = 2, observe_cycles: int = 0,
    ) -> tuple[ResponseObservation, ...]:
        """Verify obligations, then optionally sample explicit idle edges.

        timeout_cycles bounds the requested observe_cycles count. It does not
        wait for a response that the leaf cannot acknowledge or identify.
        """
        self._require_active()
        if (type(timeout_cycles) is not int or type(observe_cycles) is not int
                or not 0 <= observe_cycles <= timeout_cycles or timeout_cycles < 1):
            raise ValueError("finish requires 0 <= observe_cycles <= timeout_cycles and a positive budget")
        self._checker.finish()
        observations = []
        if observe_cycles and self._monitor.inputs() != CycleRequest():
            raise AssertionError("finish observation requires an explicit idle transaction first")
        for _ in range(observe_cycles):
            observations.append(await self._window(CycleRequest(), Phase.EDGE_SETTLED, drive=False))
        self._checker.finish()
        self._finished = True
        return tuple(observations)
